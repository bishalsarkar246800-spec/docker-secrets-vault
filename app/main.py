from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
import os
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Depends, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import engine, Base, SessionLocal, get_db
from app.models import User, UserRole
from app.auth import hash_password
from app.rotator import check_and_run_scheduled_rotations
from app.schemas import HealthCheckResponse
from app.routes.auth_routes import router as auth_router
from app.routes.secret_routes import router as secret_router
from app.routes.audit_routes import router as audit_router
from app.routes.system_routes import router as system_router
from app.routes.docker_routes import router as docker_router

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("vault.app")

scheduler = BackgroundScheduler()


def seed_initial_admin(db: Session):
    """Seeds an initial admin user if no admin exists in the database."""
    admin_exists = db.query(User).filter(User.role == UserRole.ADMIN).first()
    if not admin_exists:
        logger.info(f"Seeding initial admin user: '{settings.INITIAL_ADMIN_USER}'")
        admin_user = User(
            username=settings.INITIAL_ADMIN_USER,
            password_hash=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin_user)
        db.commit()
        logger.info("Initial admin user created successfully.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure tables exist & seed admin
    logger.info("Initializing Vault database schemas...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_initial_admin(db)
    finally:
        db.close()

    # Startup scheduler
    interval = settings.ROTATION_CHECK_INTERVAL_SECONDS
    logger.info(f"Starting Secret Rotation Scheduler (Interval: {interval}s)...")
    scheduler.add_job(
        check_and_run_scheduled_rotations,
        "interval",
        seconds=interval,
        args=[SessionLocal],
        id="secret_rotation_job",
        replace_existing=True,
    )
    scheduler.start()

    yield

    # Shutdown scheduler
    logger.info("Shutting down Secret Rotation Scheduler...")
    scheduler.shutdown(wait=False)


app = FastAPI(
    title="Containerized Secret Vault",
    description="Production-grade credential management vault with AES-256-GCM encryption, RBAC, and automated secret rotation.",
    version="1.0.0",
    lifespan=lifespan,
)

# Include Routers
app.include_router(auth_router)
app.include_router(secret_router)
app.include_router(audit_router)
app.include_router(system_router)
app.include_router(docker_router)

# Serve Web Dashboard
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", include_in_schema=False)
def serve_dashboard():
    """Serves the futuristic retro cyber-vault web interface with no-cache headers."""
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        response = FileResponse(index_path)
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    return {"message": "Cyber-Vault API is active. Web UI not found."}


@app.get("/health", response_model=HealthCheckResponse, tags=["System Health"])
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint: checks database connection and scheduler status."""
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error(f"Health check DB ping failed: {exc}")
        db_status = f"unhealthy: {str(exc)}"

    return HealthCheckResponse(
        status="healthy" if db_status == "healthy" else "degraded",
        vault_database=db_status,
        scheduler_running=scheduler.running,
        timestamp=datetime.now(timezone.utc),
    )
