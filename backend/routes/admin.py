"""
routes/admin.py
---------------
Admin-only endpoints for reviewing activity and audit logs.

Endpoints:
  GET /admin/activity          — recent audit log entries (all users)
  GET /admin/activity/flagged  — only flagged (suspicious) entries
  GET /admin/stats             — counts summary for the dashboard
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from auth import require_admin
from database import RETENTION_DAYS, get_db

router = APIRouter(prefix="/admin", tags=["Admin"])


def _get_username_map(db) -> dict[str, str]:
    """Build a lookup map of user_id string -> username."""
    return {
        str(u["_id"]): u["username"]
        for u in db.users.find({}, {"_id": 1, "username": 1})
    }


def _format_log(doc: dict, user_map: dict[str, str] | None = None) -> dict:
    uid = doc.get("user_id")
    username = (user_map or {}).get(uid) or doc.get("username") or uid
    return {
        "log_id":       str(doc["_id"]),
        "user_id":      uid,
        "username":     username,
        "action":       doc.get("action"),
        "detail":       doc.get("detail"),
        "performed_by": doc.get("performed_by"),
        "changes":      doc.get("changes"),
        "calc_id":      doc.get("calc_id"),
        "timestamp":    doc.get("timestamp"),
        "flagged":      doc.get("flagged", False),
    }


@router.get("/activity")
def get_activity(
    limit: int = 500,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns the most recent audit log entries (last 14 days) across all users.
    Default limit: 500 entries. Max: 500.
    """
    limit = min(limit, 500)
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    user_map = _get_username_map(db)
    logs = db.audit_logs.find({"timestamp": {"$gte": cutoff}}).sort("timestamp", -1).limit(limit)
    return {
        "activity": [_format_log(doc, user_map) for doc in logs]
    }


@router.get("/activity/flagged")
def get_flagged_activity(
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns only flagged audit log entries (last 14 days) for review.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    user_map = _get_username_map(db)
    logs = db.audit_logs.find({"flagged": True, "timestamp": {"$gte": cutoff}}).sort("timestamp", -1).limit(200)
    return {
        "flagged_activity": [_format_log(doc, user_map) for doc in logs]
    }


@router.get("/stats")
def get_stats(
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns a quick summary for the admin dashboard.
    """
    return {
        "total_members":      db.users.count_documents({"role": "hub_member"}),
        "active_members":     db.users.count_documents({"role": "hub_member", "is_active": True}),
        "disabled_members":   db.users.count_documents({"role": "hub_member", "is_active": False}),
        "total_calculations": db.calculations.count_documents({}),
        "flagged_entries":    db.audit_logs.count_documents({"flagged": True}),
        "total_audit_logs":   db.audit_logs.count_documents({}),
    }
