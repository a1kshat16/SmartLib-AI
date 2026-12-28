from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

import backend.app.models  # noqa: F401
from backend.app.database.base import Base
from backend.app.database.session import engine

TABLES = Base.metadata.tables


@pytest.fixture
def connection():
    with engine.connect() as conn:
        transaction = conn.begin()

        try:
            yield conn
        finally:
            transaction.rollback()


def test_postgresql_connection(connection):
    result = connection.execute(text("SELECT 1")).scalar_one()

    assert result == 1


def test_application_tables(connection):
    tables = set(
        connection.execute(
            text(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                """
            )
        ).scalars()
    )

    assert len(TABLES) == 47
    assert set(TABLES).issubset(tables)


def test_database_revision(connection):
    revision = connection.execute(
        text("SELECT version_num FROM alembic_version")
    ).scalar_one()

    assert revision == "standalone_4k"


def test_required_extensions(connection):
    extensions = set(
        connection.execute(text("SELECT extname FROM pg_extension")).scalars()
    )

    assert {
        "vector",
        "citext",
        "pg_trgm",
        "pgcrypto",
    }.issubset(extensions)


def test_vector_distance(connection):
    result = connection.execute(
        text(
            """
            SELECT '[1,0,0]'::vector
            <=> '[1,0,0]'::vector
            """
        )
    ).scalar_one()

    assert result == pytest.approx(0.0)


def test_orthogonal_vector_distance(connection):
    result = connection.execute(
        text(
            """
            SELECT '[1,0,0]'::vector
            <=> '[0,1,0]'::vector
            """
        )
    ).scalar_one()

    assert result == pytest.approx(1.0)


def test_full_text_search(connection):
    result = connection.execute(
        text(
            """
            SELECT
                to_tsvector(
                    'simple',
                    'Artificial intelligence and machine learning'
                )
                @@ plainto_tsquery('simple', 'machine learning')
            """
        )
    ).scalar_one()

    assert result is True


def test_hnsw_index_exists(connection):
    definition = connection.execute(
        text(
            """
            SELECT indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            AND indexname = 'ix_document_embeddings_hnsw'
            """
        )
    ).scalar_one()

    assert "USING hnsw" in definition
    assert "vector_cosine_ops" in definition


def test_gin_index_exists(connection):
    definition = connection.execute(
        text(
            """
            SELECT indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            AND indexname = 'ix_document_chunks_search_vector'
            """
        )
    ).scalar_one()

    assert "USING gin" in definition


def test_seeded_university(connection):
    university = TABLES["universities"]

    result = (
        connection.execute(select(university).where(university.c.code == "DEMO-UNI"))
        .mappings()
        .one()
    )

    assert result["name"] == "Demo University"


def test_seeded_roles(connection):
    roles = TABLES["roles"]

    result = set(connection.execute(select(roles.c.code)).scalars())

    assert {
        "super_admin",
        "university_admin",
        "librarian",
        "faculty",
        "student",
    }.issubset(result)


def test_seeded_admin(connection):
    users = TABLES["users"]

    admin = (
        connection.execute(select(users).where(users.c.username == "smartlib_admin"))
        .mappings()
        .one()
    )

    assert admin["password_hash"].startswith("$argon2")
    assert admin["is_verified"] is True
    assert admin["status"] == "active"


def test_seeded_book_inventory(connection):
    copies = TABLES["book_copies"]

    count = connection.execute(
        select(func.count())
        .select_from(copies)
        .where(copies.c.accession_number.like("DEMO-%"))
    ).scalar_one()

    assert count == 30


def test_unique_university_code(connection):
    universities = TABLES["universities"]

    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(
            universities.insert().values(
                name="Duplicate Test University",
                code="DEMO-UNI",
            )
        )


def test_invalid_college_foreign_key(connection):
    colleges = TABLES["colleges"]

    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(
            colleges.insert().values(
                university_id=uuid4(),
                name="Invalid College",
                code="INVALID-TEST",
            )
        )

        connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_cross_university_library_constraint(connection):
    universities = TABLES["universities"]
    colleges = TABLES["colleges"]
    libraries = TABLES["libraries"]

    college = (
        connection.execute(select(colleges).where(colleges.c.code == "DEMO-ENG"))
        .mappings()
        .one()
    )

    other_university = connection.execute(
        universities.insert()
        .values(
            name="Integration Test University",
            code=f"TEST-{uuid4().hex[:12]}",
        )
        .returning(universities.c.id)
    ).scalar_one()

    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(
            libraries.insert().values(
                university_id=other_university,
                college_id=college["id"],
                name="Invalid Cross-Tenant Library",
                code="INVALID-LIB",
            )
        )

        connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
