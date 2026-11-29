import json
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic_settings import BaseSettings, SettingsConfigDict

# RDS CA bundle shipped inside the artifact by the build step; used when
# DB_SSL_CA is not set explicitly (RDS enforces TLS via rds.force_ssl).
_BUNDLED_CA = Path(__file__).resolve().parent.parent / "certs" / "rds-global-bundle.pem"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Non-sensitive — lives in .env
    APP_ENV: str = "development"
    MAPS_URL: str = "http://localhost:3000"

    SECRET_NAME: str = "procal-dev-secrets"
    AWS_REGION: str = "ap-southeast-3"

    RDS_HOST: str = "localhost"
    DB_SSL_CA: str = ""

    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    BOOTSTRAP_ADMIN_EMAIL: str = ""
    BOOTSTRAP_ADMIN_NAME: str = "Admin"
    BOOTSTRAP_PM_EMAIL: str = ""
    BOOTSTRAP_PM_NAME: str = "PM"
    BOOTSTRAP_APPROVER_EMAIL: str = ""
    BOOTSTRAP_APPROVER_NAME: str = "Approver"

    # SQS — non-sensitive, lives in .env
    SQS_QUEUE_URL: str = ""
    # Local dev only: point boto3 at ElasticMQ. Empty in prod → real AWS SQS.
    SQS_ENDPOINT_URL: str = ""

    # Observability (see app/observability.py). Tracing stays off until an
    # OTLP endpoint is configured; the OTel SDK also reads the OTEL_* vars.
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # json | text
    OTEL_SERVICE_NAME: str = "dora"
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""

    # Sensitive — populated from AWS Secrets Manager at runtime
    DATABASE_URL: str = ""
    JWT_SECRET: str = ""


def _load_settings() -> Settings:
    base = Settings()

    # In test mode skip AWS — tests use in-memory SQLite and mock SQS.
    if base.APP_ENV == "test":
        return Settings.model_validate({
            **base.model_dump(),
            "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
            "JWT_SECRET": "test-secret-do-not-use-in-production",
            "SQS_QUEUE_URL": "https://sqs.test.local/test/test-queue",
            "DB_SSL_CA": "",
        })

    # Env-first: when DATABASE_URL and JWT_SECRET are provided directly
    # (docker-compose local runs), skip Secrets Manager entirely so a cold
    # start needs no AWS credentials.
    if base.DATABASE_URL and base.JWT_SECRET:
        return base

    try:
        client = boto3.client("secretsmanager", region_name=base.AWS_REGION)
        secret = json.loads(
            client.get_secret_value(SecretId=base.SECRET_NAME)["SecretString"]
        )
    except (BotoCoreError, ClientError) as e:
        raise RuntimeError(
            f"Failed to fetch secrets from AWS Secrets Manager "
            f"(secret: {base.SECRET_NAME}): {e}"
        )

    db_password = secret["DB_PASSWORD"]
    database_url = (
        f"postgresql+asyncpg://dora:{db_password}@{base.RDS_HOST}:5432/dora"
    )

    db_ssl_ca = base.DB_SSL_CA
    if not db_ssl_ca and _BUNDLED_CA.is_file():
        db_ssl_ca = str(_BUNDLED_CA)

    return Settings.model_validate({
        **base.model_dump(),
        "DATABASE_URL": database_url,
        "JWT_SECRET": secret["JWT_SECRET"],
        "DB_SSL_CA": db_ssl_ca,
    })


settings = _load_settings()
