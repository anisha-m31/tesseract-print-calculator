"""
routes/admin.py
---------------
Admin-only endpoints for reviewing activity and audit logs.

Endpoints:
  GET /admin/activity          — recent audit log entries (all users)
  GET /admin/activity/flagged  — only flagged (suspicious) entries
  GET /admin/stats             — counts summary for the dashboard
"""

from fastapi import APIRouter, Depends, HTTPException, status

from auth import require_admin
from database import get_db

router = APIRouter(prefix="/admin", tags=["Admin"])


def _format_log(doc: dict) -> dict:
    return {
        "log_id":       str(doc["_id"]),
        "user_id":      doc.get("user_id"),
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
    limit: int = 100,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns the most recent audit log entries across all users.
    Default limit: 100 entries. Max: 500.
    """
    limit = min(limit, 500)
    logs = db.audit_logs.find({}).sort("timestamp", -1).limit(limit)
    return {
        "activity": [_format_log(doc) for doc in logs]
    }


@router.get("/activity/flagged")
def get_flagged_activity(
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Returns only flagged (suspicious) audit log entries for review.
    No automatic penalty is applied — admin reviews and decides.
    """
    logs = db.audit_logs.find({"flagged": True}).sort("timestamp", -1).limit(200)
    return {
        "flagged_activity": [_format_log(doc) for doc in logs]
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
