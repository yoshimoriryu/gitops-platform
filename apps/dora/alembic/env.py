import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.config import settings
from app.db.session import CONNECT_ARGS, Base
from app.models import approval, estimate, login_token, rate_catalog, user  # noqa: F401

target_metadata = Base.metadata

# Pull the DB URL from application settings so migrations always run against the
# same database the app uses (Secrets Manager in prod, sqlite in test), rather
# than the placeholder in alembic.ini. An explicit -x db_url=... override wins,
# which is handy for autogenerate/verification against a throwaway sqlite url.
_x_args = context.get_x_argument(as_dictionary=True)
_db_url = _x_args.get("db_url") or settings.DATABASE_URL
config.set_main_option("sqlalchemy.url", _db_url)


def do_run_migrations(connection):
    is_sqlite = connection.dialect.name == "sqlite"
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        # Batch mode lets ALTER-based ops work on sqlite (used only when
        # verifying migrations against a throwaway sqlite url).
        render_as_batch=is_sqlite,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    # TLS context from the app (RDS enforces SSL); sqlite overrides skip it.
    connect_args = CONNECT_ARGS if _db_url.startswith("postgresql") else {}
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online():
    asyncio.run(run_async_migrations())


run_migrations_online()
