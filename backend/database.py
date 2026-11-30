"""
database.py
-----------
Central place for:
  - Creating the MongoDB client (lazy, one instance shared app-wide)
  - Exposing a get_db() helper used by every route
  - Setting up collections and indexes on first startup
  - Seeding the default admin account and pricing rates
"""

import os
from datetime import datetime, timezone
from urllib.parse import quote_plus, urlparse, urlunparse

import certifi
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient
from pymongo.errors import DuplicateKeyError

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("DATABASE_NAME", "tesseract_print_manager")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "changeme123")

# ── Password hashing ─────────────────────────────────────────────────
password_hasher = PasswordHash((Argon2Hasher(),))


def hash_password(plain: str) -> str:
    return password_hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hasher.verify(plain, hashed)


# ── URI encoding ─────────────────────────────────────────────────────
def _encode_uri(uri: str) -> str:
    """URL-encode username and password in a MongoDB URI."""
    try:
        parsed = urlparse(uri)
        if parsed.username and parsed.password:
            user = quote_plus(parsed.username)
            pw = quote_plus(parsed.password)
            netloc = (
                f"{user}:{pw}@{parsed.hostname}:{parsed.port}"
                if parsed.port
                else f"{user}:{pw}@{parsed.hostname}"
            )
            return urlunparse((
                parsed.scheme, netloc, parsed.path,
                parsed.params, parsed.query, parsed.fragment,
            ))
    except Exception:
        pass
    return uri


# ── Singleton client ─────────────────────────────────────────────────
_client: MongoClient | None = None
_db = None


def get_client() -> MongoClient:
    """Return the shared MongoClient, creating it on first call."""
    global _client
    if _client is None:
        if not MONGODB_URI:
            raise RuntimeError("MONGODB_URI is not set in backend/.env")
        _client = MongoClient(
            _encode_uri(MONGODB_URI),
            serverSelectionTimeoutMS=5000,
            tlsCAFile=certifi.where(),
        )
    return _client


def get_db():
    """Return the application database. Use this in every route."""
    global _db
    if _db is None:
        _db = get_client()[DATABASE_NAME]
    return _db


# ── Default pricing rates ─────────────────────────────────────────────
# These are the original calculator defaults. Do NOT change them
# without explicit approval — calculation accuracy is the top priority.
DEFAULT_RATES = {
    "electricity_per_hour": 5.0,       # ₹ per hour
    "material_per_gram": 0.75,         # ₹ per gram
    "depreciation_per_hour": 1.0,      # ₹ per hour
    "maintenance_per_hour": 2.0,       # ₹ per hour
    "labour_per_job": 60.0,            # ₹ fixed per job
    "rent_per_hour": 8.5,              # ₹ per hour
    "dealer_multiplier": 1.6,
    "retail_multiplier": 1.3,
}


# ── Collection & index setup ─────────────────────────────────────────
def setup_collections(db) -> None:
    """
    Create indexes for all four collections.
    MongoDB creates the collection automatically on first insert,
    so we only need to ensure indexes exist.
    """
    existing = db.list_collection_names()

    # ── users ────────────────────────────────────────────────────────
    # username must be unique; we also query by role frequently
    db.users.create_index([("username", ASCENDING)], unique=True)
    db.users.create_index([("role", ASCENDING)])

    # ── pricing_rates ────────────────────────────────────────────────
    # Only one document is ever "active"; we also keep history
    db.pricing_rates.create_index([("is_active", ASCENDING)])
    db.pricing_rates.create_index([("updated_at", ASCENDING)])

    # ── calculations ─────────────────────────────────────────────────
    # Queried by user and by time; admin queries all users
    db.calculations.create_index([("user_id", ASCENDING)])
    db.calculations.create_index([("timestamp", ASCENDING)])
    db.calculations.create_index([
        ("user_id", ASCENDING),
        ("timestamp", ASCENDING),
    ])

    # ── audit_logs ───────────────────────────────────────────────────
    # Queried by user, action type, and time
    db.audit_logs.create_index([("user_id", ASCENDING)])
    db.audit_logs.create_index([("action", ASCENDING)])
    db.audit_logs.create_index([("timestamp", ASCENDING)])
    db.audit_logs.create_index([("flagged", ASCENDING)])

    print("✅ Database indexes created/verified.")


# ── Seed data ────────────────────────────────────────────────────────
def seed_admin(db) -> None:
    """
    Insert the default admin account if no admin exists yet.
    The password comes from ADMIN_PASSWORD in .env.
    Change it immediately after first login.
    """
    existing_admin = db.users.find_one({"role": "admin"})
    if existing_admin:
        print("ℹ️  Admin account already exists — skipping seed.")
        return

    now = datetime.now(timezone.utc)
    db.users.insert_one({
        "username": ADMIN_USERNAME,
        "password_hash": hash_password(ADMIN_PASSWORD),
        "role": "admin",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    })

    # Log the creation in audit_logs
    db.audit_logs.insert_one({
        "user_id": None,
        "action": "admin_account_created",
        "detail": f"Initial admin account '{ADMIN_USERNAME}' seeded at startup.",
        "timestamp": now,
        "flagged": False,
    })

    print(f"✅ Admin account '{ADMIN_USERNAME}' created.")


def seed_pricing_rates(db) -> None:
    """
    Insert the default pricing rates if no active rates document exists.
    """
    existing = db.pricing_rates.find_one({"is_active": True})
    if existing:
        print("ℹ️  Pricing rates already exist — skipping seed.")
        return

    now = datetime.now(timezone.utc)
    db.pricing_rates.insert_one({
        **DEFAULT_RATES,
        "is_active": True,
        "updated_at": now,
        "updated_by": ADMIN_USERNAME,
        "note": "Default rates seeded at application startup.",
    })

    print("✅ Default pricing rates seeded.")


# ── Entry point called at app startup ────────────────────────────────
def init_db() -> None:
    """
    Called once when FastAPI starts.
    Sets up indexes and seeds required data.
    """
    print("🔧 Initialising database...")
    db = get_db()
    setup_collections(db)
    seed_admin(db)
    seed_pricing_rates(db)
    print("🚀 Database ready.")
