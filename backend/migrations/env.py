"""Alembic configuration for the standalone SmartLib backend."""

from alembic import context
from sqlalchemy import create_engine, pool

import backend.app.models  # noqa: F401
from backend.app.core.config import settings
from backend.app.database.base import Base

target_metadata = Base.metadata
url = settings.DATABASE_URL.get_secret_value()


def run_migrations_offline():
    raise RuntimeError("This reconstructed baseline requires a live, empty PostgreSQL database.")


def run_migrations_online():
    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
