"""
routes/users.py
---------------
Admin-only endpoints for managing Hub members.

Endpoints:
  POST   /users/            — create a new hub member account
  GET    /users/            — list all hub members
  GET    /users/{user_id}   — get a single member's details
  PATCH  /users/{user_id}   — enable or disable a member account
  DELETE /users/{user_id}   — permanently delete a member account
"""

from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth import require_admin
from database import get_db, hash_password

router = APIRouter(prefix="/users", tags=["User Management"])


# ── Helper ────────────────────────────────────────────────────────────

def _log(db, admin_username: str, user_id, action: str, detail: str, username: str | None = None):
    doc = {
        "user_id": str(user_id),
        "action": action,
        "detail": detail,
        "performed_by": admin_username,
        "timestamp": datetime.now(timezone.utc),
        "flagged": False,
    }
    if username:
        doc["username"] = username
    db.audit_logs.insert_one(doc)


def _format_user(user: dict) -> dict:
    """Convert a MongoDB user document to a safe API response (no password hash)."""
    return {
        "user_id": str(user["_id"]),
        "username": user["username"],
        "role": user["role"],
        "is_active": user.get("is_active", True),
        "created_at": user.get("created_at"),
        "updated_at": user.get("updated_at"),
    }


# ── Request models ────────────────────────────────────────────────────

class CreateMemberRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=100)


class UpdateMemberRequest(BaseModel):
    is_active: bool


# ── Endpoints ─────────────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_member(
    body: CreateMemberRequest,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Creates a new Hub member account.
    Returns 409 if the username is already taken.
    """
    # Check username is not already taken
    if db.users.find_one({"username": body.username}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{body.username}' is already taken.",
        )

    now = datetime.now(timezone.utc)
    result = db.users.insert_one({
        "username": body.username,
        "password_hash": hash_password(body.password),
        "role": "hub_member",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    })

    _log(
        db,
        admin_username=current_user["username"],
        user_id=result.inserted_id,
        action="member_created",
        detail=f"Admin '{current_user['username']}' created hub member '{body.username}'.",
    )

    new_user = db.users.find_one({"_id": result.inserted_id})
    return {
        "message": f"Hub member '{body.username}' created successfully.",
        "user": _format_user(new_user),
    }


@router.get("/")
def list_members(
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns all hub member accounts (never includes password hashes).
    """
    members = db.users.find({"role": "hub_member"})
    return {
        "members": [_format_user(m) for m in members]
    }


@router.get("/{user_id}")
def get_member(
    user_id: str,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns a single hub member's details by their user_id.
    """
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user_id format.",
        )

    user = db.users.find_one({"_id": oid, "role": "hub_member"})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hub member not found.",
        )

    return _format_user(user)


@router.patch("/{user_id}")
def update_member_status(
    user_id: str,
    body: UpdateMemberRequest,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Enables or disables a hub member account.
    A disabled member cannot log in.
    """
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user_id format.",
        )

    user = db.users.find_one({"_id": oid, "role": "hub_member"})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hub member not found.",
        )

    db.users.update_one(
        {"_id": oid},
        {"$set": {
            "is_active": body.is_active,
            "updated_at": datetime.now(timezone.utc),
        }}
    )

    action = "member_enabled" if body.is_active else "member_disabled"
    detail = (
        f"Admin '{current_user['username']}' "
        f"{'enabled' if body.is_active else 'disabled'} "
        f"member '{user['username']}'."
    )
    _log(db, current_user["username"], oid, action, detail)

    return {
        "message": f"Member '{user['username']}' has been "
                   f"{'enabled' if body.is_active else 'disabled'}.",
        "user_id": user_id,
        "is_active": body.is_active,
    }


@router.delete("/{user_id}")
def delete_member(
    user_id: str,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Permanently deletes a hub member account.
    """
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user_id format.",
        )

    user = db.users.find_one({"_id": oid, "role": "hub_member"})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hub member not found.",
        )

    db.users.delete_one({"_id": oid})

    _log(
        db,
        admin_username=current_user["username"],
        user_id=oid,
        action="member_deleted",
        detail=f"Admin '{current_user['username']}' deleted hub member '{user['username']}'.",
        username=user["username"],
    )

    return {
        "message": f"Member '{user['username']}' has been deleted.",
        "user_id": user_id,
    }
