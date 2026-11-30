"""
reset_admin_password.py
-----------------------
One-time utility script.
Run this from the backend/ folder to fix the admin password in the database.

Usage:
    .\.venv\Scripts\python.exe reset_admin_password.py
"""

from database import get_db, hash_password, verify_password
from datetime import datetime, timezone

def main():
    db = get_db()

    user = db.users.find_one({"role": "admin"})
    if not user:
        print("❌ No admin account found in the database.")
        return

    print(f"Found admin: '{user['username']}'")

    # Test which password is currently stored
    if verify_password("changeme123", user["password_hash"]):
        print("ℹ️  Current password is the default 'changeme123' — updating now...")
    elif verify_password("TesseractAdmin@2024", user["password_hash"]):
        print("✅ Password is already 'TesseractAdmin@2024' — no change needed.")
        return
    else:
        print("ℹ️  Unknown password stored — resetting to 'TesseractAdmin@2024'...")

    # Reset the password
    new_hash = hash_password("TesseractAdmin@2024")
    db.users.update_one(
        {"role": "admin"},
        {"$set": {
            "password_hash": new_hash,
            "updated_at": datetime.now(timezone.utc),
        }}
    )

    # Log it
    db.audit_logs.insert_one({
        "user_id": str(user["_id"]),
        "action": "admin_password_reset",
        "detail": "Admin password reset via reset_admin_password.py script.",
        "timestamp": datetime.now(timezone.utc),
        "flagged": False,
    })

    print("✅ Admin password updated to 'TesseractAdmin@2024'.")
    print("✅ Audit log entry written.")
    print()
    print("You can now log in with:")
    print("  Username: admin")
    print("  Password: TesseractAdmin@2024")

if __name__ == "__main__":
    main()
