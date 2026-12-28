"""Check project dependencies, config, and service connectivity."""

import sys

from sqlalchemy.orm import configure_mappers

import backend.app.models  # noqa: F401
from backend.app.core.redis_client import check_redis_connection
from backend.app.database.base import Base
from backend.app.database.session import check_database_connection
from backend.app.main import app


def main():
    configure_mappers()
    print(f"Python: {sys.version.split()[0]}")
    print(f"Registered tables: {len(Base.metadata.tables)}")
    operations = sum(
        1 for path in app.openapi()["paths"].values()
        for method in path if method in {"get", "post", "put", "patch", "delete"}
    )
    print(f"OpenAPI operations: {operations}")
    db_ok = check_database_connection()
    redis_ok = check_redis_connection()
    print(f"PostgreSQL connected: {db_ok}")
    print(f"Redis connected: {redis_ok}")
    if not (db_ok and redis_ok):
        raise SystemExit("Services unavailable. Start Docker and check .env connection settings.")
    print("Environment checks passed.")


if __name__ == "__main__":
    main()
