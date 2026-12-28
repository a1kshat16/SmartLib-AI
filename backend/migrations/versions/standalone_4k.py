"""Reconstructed initial schema for new installations of SmartLib Phase 4K.

The original revision history was not part of the supplied source archive.
Do not apply this independent baseline to a database from a previous repository.
"""

from alembic import op
from sqlalchemy import inspect, text

import backend.app.models  # noqa: F401
from backend.app.database.base import Base

revision = "standalone_4k"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        raise RuntimeError("SmartLib requires PostgreSQL")
    existing = set(inspect(bind).get_table_names(schema="public"))
    application_tables = existing.intersection(Base.metadata.tables)
    if application_tables:
        raise RuntimeError("Existing SmartLib tables found. Use an empty database for this baseline.")
    for name in ("vector", "citext", "pg_trgm", "pgcrypto"):
        bind.execute(text(f'CREATE EXTENSION IF NOT EXISTS "{name}"'))
    Base.metadata.create_all(bind=bind, checkfirst=False)


def downgrade():
    raise RuntimeError(
        "Downgrading the reconstructed baseline would delete all library data. "
        "For a temporary demo, create a separate clean database instead."
    )
