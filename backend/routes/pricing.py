"""
routes/pricing.py
-----------------
Pricing rate management endpoints.

Endpoints:
  GET /pricing        — any logged-in user can view the current active rates
  PUT /pricing        — admin only, update rates and record the change

The original default rates from the existing calculator are preserved exactly.
Any update creates a NEW rates document (the old one is kept for history),
so that historical calculations always know what rates were in effect.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth import get_current_user, require_admin
from database import DEFAULT_RATES, get_db

router = APIRouter(prefix="/pricing", tags=["Pricing"])


# ── Request model ─────────────────────────────────────────────────────
# Every field is optional — admin can update just one rate at a time.

class UpdateRatesRequest(BaseModel):
    electricity_per_hour: float | None = Field(default=None, gt=0)
    material_per_gram: float | None = Field(default=None, gt=0)
    depreciation_per_hour: float | None = Field(default=None, gt=0)
    maintenance_per_hour: float | None = Field(default=None, gt=0)
    labour_per_job: float | None = Field(default=None, gt=0)
    rent_per_hour: float | None = Field(default=None, gt=0)
    dealer_multiplier: float | None = Field(default=None, gt=0)
    retail_multiplier: float | None = Field(default=None, gt=0)


# ── Helper ────────────────────────────────────────────────────────────

def _get_active_rates(db) -> dict:
    """Return the currently active pricing rates document."""
    rates = db.pricing_rates.find_one({"is_active": True})
    if not rates:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No active pricing rates found. Contact the admin.",
        )
    return rates


def _format_rates(doc: dict) -> dict:
    """Convert a rates MongoDB document to a clean API response."""
    return {
        "rates_id": str(doc["_id"]),
        "electricity_per_hour": doc["electricity_per_hour"],
        "material_per_gram": doc["material_per_gram"],
        "depreciation_per_hour": doc["depreciation_per_hour"],
        "maintenance_per_hour": doc["maintenance_per_hour"],
        "labour_per_job": doc["labour_per_job"],
        "rent_per_hour": doc["rent_per_hour"],
        "dealer_multiplier": doc["dealer_multiplier"],
        "retail_multiplier": doc["retail_multiplier"],
        "updated_at": doc.get("updated_at"),
        "updated_by": doc.get("updated_by"),
        "note": doc.get("note"),
    }


# ── Endpoints ─────────────────────────────────────────────────────────

@router.get("/")
def get_current_rates(
    current_user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Returns the currently active pricing rates.
    Available to any logged-in user (admin or hub member).
    Hub members need rates to understand how their prices are calculated.
    """
    rates = _get_active_rates(db)
    return _format_rates(rates)


@router.put("/")
def update_rates(
    body: UpdateRatesRequest,
    current_user: dict = Depends(require_admin),
    db=Depends(get_db),
):
    """
    Admin only.
    Updates pricing rates.

    How it works:
      1. Load the current active rates.
      2. Apply only the fields the admin provided (others stay the same).
      3. Mark the old document as inactive (preserving history).
      4. Insert a new active document with the updated rates.
      5. Write an audit log entry.

    This ensures historical calculations always know the rates used.
    """
    current = _get_active_rates(db)

    # Build the new rates by applying only the provided fields
    updated_fields = body.model_dump(exclude_none=True)

    if not updated_fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No rate values were provided. Send at least one field to update.",
        )

    new_rates = {
        "electricity_per_hour": current["electricity_per_hour"],
        "material_per_gram": current["material_per_gram"],
        "depreciation_per_hour": current["depreciation_per_hour"],
        "maintenance_per_hour": current["maintenance_per_hour"],
        "labour_per_job": current["labour_per_job"],
        "rent_per_hour": current["rent_per_hour"],
        "dealer_multiplier": current["dealer_multiplier"],
        "retail_multiplier": current["retail_multiplier"],
    }
    new_rates.update(updated_fields)

    now = datetime.now(timezone.utc)

    # Mark the current active rates as inactive
    db.pricing_rates.update_one(
        {"_id": current["_id"]},
        {"$set": {"is_active": False}}
    )

    # Insert new active rates document
    result = db.pricing_rates.insert_one({
        **new_rates,
        "is_active": True,
        "updated_at": now,
        "updated_by": current_user["username"],
        "note": f"Updated by admin '{current_user['username']}'.",
    })

    # Audit log — record exactly what changed
    changes = {
        field: {"from": current[field], "to": new_rates[field]}
        for field in updated_fields
    }
    db.audit_logs.insert_one({
        "user_id": current_user["sub"],
        "action": "pricing_rates_updated",
        "detail": f"Admin '{current_user['username']}' updated pricing rates.",
        "changes": changes,
        "timestamp": now,
        "flagged": False,
    })

    new_doc = db.pricing_rates.find_one({"_id": result.inserted_id})
    return {
        "message": "Pricing rates updated successfully.",
        "changes": changes,
        "rates": _format_rates(new_doc),
    }


@router.get("/defaults")
def get_default_rates(
    current_user: dict = Depends(require_admin),
):
    """
    Admin only.
    Returns the original default rates from the existing calculator.
    Useful for resetting rates back to the original values.
    """
    return {
        "message": "These are the original default rates from the existing calculator.",
        "defaults": DEFAULT_RATES,
    }
