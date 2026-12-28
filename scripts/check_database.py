"""Read-only database and extension verification."""

from sqlalchemy import inspect, text

import backend.app.models  # noqa: F401
from backend.app.database.base import Base
from backend.app.database.session import engine


def main():
    with engine.connect() as conn:
        tables = set(inspect(conn).get_table_names(schema="public"))
        expected = set(Base.metadata.tables)
        extensions = set(conn.execute(text("SELECT extname FROM pg_extension")).scalars())
        missing = expected - tables
        missing_extensions = {"vector", "citext", "pg_trgm", "pgcrypto"} - extensions
        revision = conn.scalar(text("SELECT version_num FROM alembic_version"))
        print(f"Application tables: {len(expected & tables)}/{len(expected)}")
        print(f"Database revision: {revision}")
        print(f"Extensions: {', '.join(sorted(extensions))}")
        if missing or missing_extensions or revision != "standalone_4k":
            raise SystemExit(f"Database check failed; missing tables={missing}; extensions={missing_extensions}")
        distance = conn.scalar(text("SELECT '[1,0,0]'::vector <=> '[1,0,0]'::vector"))
        if distance != 0:
            raise SystemExit("Vector distance check failed.")
        print("Database checks passed.")


if __name__ == "__main__":
    main()
