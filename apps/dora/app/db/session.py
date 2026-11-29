import ssl
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# ── TLS / SSL context ─────────────────────────────────────────────────────────
# Build an SSL context when a CA certificate file is configured.
# This enforces verify-full (hostname + cert chain) on every connection —
# required for AWS RDS with the global bundle.
def _make_ssl_context() -> ssl.SSLContext | None:
    if not settings.DB_SSL_CA:
        return None
    ca_path = Path(settings.DB_SSL_CA)
    if not ca_path.is_file():
        raise FileNotFoundError(
            f"DB_SSL_CA certificate not found: {ca_path.resolve()}\n"
            "Download it with:\n"
            "  curl -O https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem"
        )
    ctx = ssl.create_default_context(cafile=str(ca_path))
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    return ctx


_ssl_ctx = _make_ssl_context()
# Shared by alembic/env.py and seed.py so migrations/seed use the same TLS.
CONNECT_ARGS = {"ssl": _ssl_ctx} if _ssl_ctx else {}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    connect_args=CONNECT_ARGS,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass
