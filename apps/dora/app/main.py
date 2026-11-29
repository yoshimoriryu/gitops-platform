import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text

from app import observability
from app.config import settings
from app.db.session import SessionLocal, engine
from app.models.user import User
from app.routers import approvals, auth, estimates, rate_catalog, users

observability.configure_logging(
    level=settings.LOG_LEVEL,
    fmt=settings.LOG_FORMAT,
    service=settings.OTEL_SERVICE_NAME,
)
logger = logging.getLogger("app")


async def _ensure_bootstrap_admin() -> None:
    # Self-heal admin role on startup. seed.py can race itself when the same
    # email is bootstrapped under multiple roles (admin + approver); this makes
    # the admin assignment authoritative on every restart.
    if not settings.BOOTSTRAP_ADMIN_EMAIL:
        return
    async with SessionLocal() as db:
        result = await db.execute(
            select(User).where(User.email == settings.BOOTSTRAP_ADMIN_EMAIL)
        )
        user = result.scalar_one_or_none()
        if user and user.role != "admin":
            logger.warning(
                "Elevating %s to admin (was %s) per BOOTSTRAP_ADMIN_EMAIL",
                user.email,
                user.role,
            )
            user.role = "admin"
            await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema is owned solely by Alembic migrations (run `alembic upgrade head`
    # before starting the app). We no longer create tables at runtime.
    await _ensure_bootstrap_admin()
    logger.info(
        "dora started",
        extra={"env": settings.APP_ENV, "tracing": TRACING_ENABLED, "log_format": settings.LOG_FORMAT},
    )
    yield
    observability.shutdown_tracing()


app = FastAPI(title="dora", lifespan=lifespan)

# Middleware order (outermost first once built): OTel server span (added by
# setup_tracing, last add_middleware wins) → request-id/access log → CORS →
# routes. So the access line already sees the active span's trace_id.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.MAPS_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(observability.RequestContextMiddleware)
observability.setup_metrics(app)
TRACING_ENABLED = observability.setup_tracing(
    app,
    engine,
    service=settings.OTEL_SERVICE_NAME,
    environment=settings.APP_ENV,
    endpoint=settings.OTEL_EXPORTER_OTLP_ENDPOINT,
)


@app.get("/health", include_in_schema=False)
async def health():
    """Liveness: the process is up. No dependencies checked."""
    return {"status": "ok"}


@app.get("/ready", include_in_schema=False)
async def ready():
    """Readiness: can we reach the database? 503 pulls the pod out of the Service."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001 — any DB failure means not ready
        logger.warning("readiness check failed", extra={"err": str(e)})
        return JSONResponse({"status": "unavailable", "db": "down"}, status_code=503)
    return {"status": "ok", "db": "ok"}


@app.get("/easter-egg")
async def easter_egg():
    return {"message": "When yah, become a professional system architect"}


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(estimates.router)
app.include_router(approvals.router)
app.include_router(rate_catalog.router)
