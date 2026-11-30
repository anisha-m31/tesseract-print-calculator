"""
routes/auth.py
--------------
Authentication endpoints:
  POST /auth/login  — verify credentials, return JWT
  GET  /auth/me     — return the currently logged-in user's profile
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from auth import create_access_token, get_current_user
from database import get_db, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


class UpdateCredentialsRequest(BaseModel):
    new_username: str | None = None
    current_password: str | None = None
    new_password: str | None = None


# ── Request / Response models ─────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


# ── Helper: write an audit log entry ─────────────────────────────────

def _log(db, user_id, action: str, detail: str, flagged: bool = False):
    db.audit_logs.insert_one({
        "user_id": user_id,
        "action": action,
        "detail": detail,
        "timestamp": datetime.now(timezone.utc),
        "flagged": flagged,
    })


# ── Endpoints ─────────────────────────────────────────────────────────

@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, db=Depends(get_db)):
    """
    Accepts a username and password.
    Returns a JWT token on success.
    Returns HTTP 401 on wrong credentials.
    Returns HTTP 403 if the account is disabled.
    """
    # 1. Find the user by username
    user = db.users.find_one({"username": body.username})

    if not user:
        # Don't reveal whether the username exists — always say "invalid credentials"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    # 2. Check password
    if not verify_password(body.password, user["password_hash"]):
        # Log the failed attempt
        _log(
            db,
            user_id=str(user["_id"]),
            action="login_failed",
            detail=f"Failed login attempt for username '{body.username}' "
                   f"from {request.client.host}.",
            flagged=False,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    # 3. Check account is active
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled. Contact the admin.",
        )

    # 4. Create JWT token
    user_id = str(user["_id"])
    token = create_access_token(
        user_id=user_id,
        username=user["username"],
        role=user["role"],
    )

    # 5. Log the successful login
    _log(
        db,
        user_id=user_id,
        action="login_success",
        detail=f"User '{user['username']}' logged in from {request.client.host}.",
        flagged=False,
    )

    return LoginResponse(
        access_token=token,
        token_type="bearer",
        role=user["role"],
        username=user["username"],
    )


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user), db=Depends(get_db)):
    """
    Returns the profile of the currently logged-in user.
    Requires a valid JWT token in the Authorization header.
    Does NOT return the password hash.
    """
    user = db.users.find_one({"username": current_user["username"]})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return {
        "user_id": str(user["_id"]),
        "username": user["username"],
        "role": user["role"],
        "is_active": user.get("is_active", True),
        "created_at": user.get("created_at"),
    }


@router.patch("/me")
def update_my_credentials(
    body: UpdateCredentialsRequest,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Admin only — change own username and/or password.
    Always requires the current password to confirm identity.
    """
    from auth import require_admin
    from database import hash_password

    # Only admins can use this endpoint
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can change account credentials.",
        )

    if not body.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is required.",
        )

    # Verify current password
    user = db.users.find_one({"username": current_user["username"]})
    if not user or not verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    updates = {"updated_at": datetime.now(timezone.utc)}

    # --- Change username ---
    if body.new_username:
        new_u = body.new_username.strip()
        if len(new_u) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New username must be at least 3 characters.",
            )
        if db.users.find_one({"username": new_u, "_id": {"$ne": user["_id"]}}):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Username '{new_u}' is already taken.",
            )
        updates["username"] = new_u
        _log(
            db,
            user_id=str(user["_id"]),
            action="admin_username_changed",
            detail=f"Admin changed username from '{user['username']}' to '{new_u}'.",
        )

    # --- Change password ---
    if body.new_password:
        if len(body.new_password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password must be at least 8 characters.",
            )
        updates["password_hash"] = hash_password(body.new_password)
        _log(
            db,
            user_id=str(user["_id"]),
            action="admin_password_changed",
            detail=f"Admin '{user['username']}' changed their password.",
        )

    if len(updates) == 1:  # only updated_at, nothing else
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide new_username and/or new_password.",
        )

    db.users.update_one({"_id": user["_id"]}, {"$set": updates})

    return {
        "message": "Credentials updated successfully. Please log in again.",
        "username": updates.get("username", user["username"]),
    }
