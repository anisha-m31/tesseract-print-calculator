"""
routes/calculations.py
----------------------
Calculation endpoints.

Endpoints:
  POST /calculations/          — submit a calculation (admin or hub member)
  GET  /calculations/          — admin sees all; hub member sees only their own
  GET  /calculations/{calc_id} — get one calculation (own only for hub members)

Every calculation stores:
  - who ran it and when
  - the inputs (grams, hours)
  - a full snapshot of the rates used at that moment
  - all three resulting prices

This means historical calculations remain accurate even if rates change later.

Suspicious activity:
  - If a user submits more than 10 calculations in 60 seconds, the
    calculation is flagged in audit_logs for admin review.
    No automatic penalty is applied — admin reviews manually.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth import get_current_user
from calculator import calculate_prices
from database import RETENTION_DAYS, get_db

router = APIRouter(prefix="/calculations", tags=["Calculations"])

# Suspicious activity threshold
SUSPICIOUS_CALC_LIMIT = 10       # more than this many...
SUSPICIOUS_WINDOW_SECONDS = 60   # ...within this many seconds = flagged


# ── Request model ─────────────────────────────────────────────────────

class CalculationRequest(BaseModel):
    weight_grams: float = Field(..., gt=0, description="Material weight in grams")
    print_hours: float  = Field(..., gt=0, description="Print duration in hours")


# ── Helper ────────────────────────────────────────────────────────────

def _format_calc(doc: dict, role: str) -> dict:
    """
    Format a calculation document for API response.
    Hub members do NOT see mine_price — only dealer and retail.
    """
    result = {
        "calc_id":      str(doc["_id"]),
        "user_id":      doc["user_id"],
        "username":     doc.get("username"),
        "timestamp":    doc["timestamp"],
        "weight_grams": doc["weight_grams"],
        "print_hours":  doc["print_hours"],
        "dealer_price": doc["dealer_price"],
        "retail_price": doc["retail_price"],
        "rate_snapshot": doc["rate_snapshot"],
    }
    # Admin-only fields
    if role == "admin":
        result["mine_price"]  = doc["mine_price"]
        result["cost_breakdown"] = doc.get("cost_breakdown", {})
    return result


def _check_suspicious(db, user_id: str, username: str) -> bool:
    """
    Check if this user has submitted suspiciously many calculations recently.
    Returns True if the activity is suspicious (for flagging purposes only).
    """
    window_start = datetime.now(timezone.utc) - timedelta(seconds=SUSPICIOUS_WINDOW_SECONDS)
    recent_count = db.calculations.count_documents({
        "user_id": user_id,
        "timestamp": {"$gte": window_start},
    })
    return recent_count >= SUSPICIOUS_CALC_LIMIT


# ── Endpoints ─────────────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
def submit_calculation(
    body: CalculationRequest,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Submit a calculation. Available to admin and hub members.

    - Loads the currently active pricing rates.
    - Runs the formula.
    - Saves the result with a full rate snapshot.
    - Checks for suspicious activity and flags if needed.
    - Hub members receive only dealer_price and retail_price.
    - Admin also receives mine_price and cost breakdown.
    """
    # 1. Get active rates
    rates_doc = db.pricing_rates.find_one({"is_active": True})
    if not rates_doc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No active pricing rates found. Contact the admin.",
        )

    # 2. Run the formula
    prices = calculate_prices(
        weight_grams=body.weight_grams,
        print_hours=body.print_hours,
        rates=rates_doc,
    )

    # 3. Build the rate snapshot (the rates used for THIS calculation)
    rate_snapshot = {
        "rates_id":              str(rates_doc["_id"]),
        "electricity_per_hour":  rates_doc["electricity_per_hour"],
        "material_per_gram":     rates_doc["material_per_gram"],
        "depreciation_per_hour": rates_doc["depreciation_per_hour"],
        "maintenance_per_hour":  rates_doc["maintenance_per_hour"],
        "labour_per_job":        rates_doc["labour_per_job"],
        "rent_per_hour":         rates_doc["rent_per_hour"],
        "dealer_multiplier":     rates_doc["dealer_multiplier"],
        "retail_multiplier":     rates_doc["retail_multiplier"],
    }

    now = datetime.now(timezone.utc)
    user_id = current_user["sub"]

    # 4. Check for suspicious activity BEFORE saving
    is_suspicious = _check_suspicious(db, user_id, current_user["username"])

    # 5. Save calculation to database
    result = db.calculations.insert_one({
        "user_id":      user_id,
        "username":     current_user["username"],
        "timestamp":    now,
        "weight_grams": body.weight_grams,
        "print_hours":  body.print_hours,
        "mine_price":   prices["mine_price"],
        "dealer_price": prices["dealer_price"],
        "retail_price": prices["retail_price"],
        "cost_breakdown": {
            "electricity":    prices["electricity"],
            "material":       prices["material"],
            "depreciation":   prices["depreciation"],
            "maintenance":    prices["maintenance"],
            "rent":           prices["rent"],
            "labour":         prices["labour"],
        },
        "rate_snapshot": rate_snapshot,
        "flagged":       is_suspicious,
    })

    # 6. Write audit log (and flag if suspicious)
    db.audit_logs.insert_one({
        "user_id": user_id,
        "action":  "calculation_submitted",
        "detail":  (
            f"User '{current_user['username']}' submitted calculation: "
            f"{body.weight_grams}g, {body.print_hours}h. "
            f"Dealer: {prices['dealer_price']}, Retail: {prices['retail_price']}."
        ),
        "calc_id":  str(result.inserted_id),
        "timestamp": now,
        "flagged":   is_suspicious,
    })

    # 7. Build response — hub members don't see mine_price
    role = current_user["role"]
    response = {
        "calc_id":      str(result.inserted_id),
        "timestamp":    now,
        "weight_grams": body.weight_grams,
        "print_hours":  body.print_hours,
        "dealer_price": prices["dealer_price"],
        "retail_price": prices["retail_price"],
    }
    if role == "admin":
        response["mine_price"]     = prices["mine_price"]
        response["cost_breakdown"] = prices
    if is_suspicious:
        response["warning"] = (
            "Unusual activity detected. This calculation has been flagged for admin review."
        )

    return response


@router.get("/")
def list_calculations(
    current_user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Returns calculations.
    - Admin: sees all calculations from all users.
    - Hub member: sees only their own calculations.
    """
    role    = current_user["role"]
    user_id = current_user["sub"]
    cutoff  = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)

    query = {"timestamp": {"$gte": cutoff}} if role == "admin" else {"user_id": user_id, "timestamp": {"$gte": cutoff}}
    docs  = db.calculations.find(query).sort("timestamp", -1).limit(500)

    return {
        "calculations": [_format_calc(d, role) for d in docs]
    }


@router.get("/{calc_id}")
def get_calculation(
    calc_id: str,
    current_user: dict = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Returns a single calculation by ID.
    Hub members can only retrieve their own calculations.
    Admin can retrieve any calculation.
    """
    try:
        oid = ObjectId(calc_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid calc_id format.",
        )

    doc = db.calculations.find_one({"_id": oid})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calculation not found.",
        )

    # Hub members can only see their own
    if current_user["role"] != "admin" and doc["user_id"] != current_user["sub"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You can only view your own calculations.",
        )

    return _format_calc(doc, current_user["role"])
