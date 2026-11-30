"""
auth.py
-------
JWT token utilities and FastAPI dependency functions.

This module handles:
  - Creating JWT tokens on login
  - Validating JWT tokens on every protected request
  - Role-based access control (admin vs hub_member)

IMPORTANT: All authorization decisions happen here on the backend.
The frontend never makes security decisions — it only displays results.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# HTTPBearer reads the "Authorization: Bearer <token>" header automatically
bearer_scheme = HTTPBearer()


# ── Token creation ────────────────────────────────────────────────────

def create_access_token(user_id: str, username: str, role: str) -> str:
    """
    Create a signed JWT token for a successfully logged-in user.

    The token contains:
      - sub:      the user's MongoDB _id as a string (subject)
      - username: their login name
      - role:     "admin" or "hub_member"
      - exp:      expiry timestamp (default 60 minutes from now)
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ── Token validation ──────────────────────────────────────────────────

def _decode_token(token: str) -> dict:
    """
    Decode and validate a JWT token.
    Raises HTTP 401 if the token is missing, expired, or tampered with.
    """
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please log in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token. Please log in again.",
        )


# ── FastAPI dependencies ──────────────────────────────────────────────
# Use these as Depends() arguments on any protected route.

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """
    Dependency: validates the JWT and returns the decoded payload.
    Use on any route that requires a logged-in user (admin or hub member).

    Returns a dict with keys: sub, username, role, exp
    """
    return _decode_token(credentials.credentials)


def require_admin(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """
    Dependency: same as get_current_user but also enforces the admin role.
    Returns HTTP 403 if the user is not an admin.
    Use on any admin-only route.
    """
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Admin role required.",
        )
    return current_user


def require_hub_member(
    current_user: dict = Depends(get_current_user),
) -> dict:
    """
    Dependency: same as get_current_user but enforces the hub_member role.
    Returns HTTP 403 if the user is not a hub member.
    Use on hub-member-only routes.
    """
    if current_user.get("role") != "hub_member":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Hub Member role required.",
        )
    return current_user
