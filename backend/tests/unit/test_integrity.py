import pytest
from sqlalchemy import ForeignKeyConstraint

from backend.app.database.base import Base
from backend.app.models.integrity import register_integrity_constraints


@pytest.mark.parametrize(
    "table_name,constraint_name",
    [
        ("libraries", "fk_library_college_university"),
        ("users", "fk_user_college_university"),
        ("users", "fk_user_department_college"),
        ("categories", "fk_category_parent_university"),
        ("books", "fk_book_category_university"),
        ("book_copies", "fk_copy_shelf_library"),
        ("reservations", "fk_reservation_copy_book"),
        ("documents", "fk_document_book_university"),
        ("documents", "fk_document_uploader_university"),
        ("document_chunks", "fk_chunk_page_document"),
        ("document_chunks", "fk_chunk_image_page"),
        ("document_chunks", "fk_chunk_table_page"),
        ("message_citations", "fk_citation_chunk_document"),
        ("chat_sessions", "fk_chat_user_university"),
        ("fines", "fk_fine_loan_user"),
    ],
)
def test_composite_foreign_key(table_name, constraint_name):

    table = Base.metadata.tables[table_name]

    constraint = next(
        item for item in table.constraints if item.name == constraint_name
    )

    assert isinstance(constraint, ForeignKeyConstraint)
    assert len(constraint.columns) == 2
    assert constraint.deferrable is True


def test_integrity_registration_is_idempotent():

    before = sum(len(table.constraints) for table in Base.metadata.tables.values())

    register_integrity_constraints()

    after = sum(len(table.constraints) for table in Base.metadata.tables.values())

    assert before == after


def test_database_table_count():
    assert len(Base.metadata.tables) == 47
