import os

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from database import get_client, get_db, init_db
from routes.admin import router as admin_router
from routes.auth import router as auth_router
from routes.calculations import router as calculations_router
from routes.pricing import router as pricing_router
from routes.users import router as users_router


# ── Startup / shutdown ────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs init_db() once when the server starts."""
    init_db()
    yield


# ── App instance ──────────────────────────────────────────────────────
app = FastAPI(
    title="Tesseract Print Manager",
    description="Backend API for Tesseract Solutions",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow both local dev and deployed Vercel frontend
# Add your Vercel URL to the ALLOWED_ORIGINS env var (comma-separated) if needed
_extra_origins = [
    o.strip()
    for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",   # VS Code Live Server
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://localhost",
        "null",                    # file:// opened directly in browser
        *_extra_origins,           # injected from environment (Vercel URL etc.)
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Routers ───────────────────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(pricing_router)
app.include_router(calculations_router)
app.include_router(admin_router)


# ── Basic endpoints ───────────────────────────────────────────────────
@app.get("/")
def home():
    return {"message": "Tesseract Print Manager API is running!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# ── Database diagnostics ──────────────────────────────────────────────
@app.get("/db-check")
def database_check():
    """Pings MongoDB and confirms the connection is alive."""
    try:
        client = get_client()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    try:
        client.admin.command("ping")
        from database import DATABASE_NAME
        return {
            "status": "connected",
            "database": DATABASE_NAME,
            "message": "MongoDB connection successful!",
        }
    except Exception as error:
        print("MONGODB CONNECTION ERROR:", repr(error))
        raise HTTPException(
            status_code=503,
            detail="MongoDB connection failed. Check the backend terminal.",
        )


@app.get("/db-status")
def database_status():
    """Shows document counts for all collections."""
    try:
        db = get_db()
        return {
            "collections": {
                "users": db.users.count_documents({}),
                "pricing_rates": db.pricing_rates.count_documents({}),
                "calculations": db.calculations.count_documents({}),
                "audit_logs": db.audit_logs.count_documents({}),
            }
        }
    except Exception as error:
        print("DB STATUS ERROR:", repr(error))
        raise HTTPException(
            status_code=503,
            detail="Could not fetch collection status. Check the backend terminal.",
        )
