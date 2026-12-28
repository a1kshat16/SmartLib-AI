from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    UniqueConstraint,
)

from backend.app.database.base import Base


def add_unique(table_name, columns, name):
    table = Base.metadata.tables[table_name]

    if any(c.name == name for c in table.constraints):
        return

    table.append_constraint(UniqueConstraint(*columns, name=name))


def add_foreign_key(
    table_name,
    local_columns,
    remote_columns,
    name,
):
    table = Base.metadata.tables[table_name]

    if any(c.name == name for c in table.constraints):
        return

    table.append_constraint(
        ForeignKeyConstraint(
            local_columns,
            remote_columns,
            name=name,
            deferrable=True,
            initially="DEFERRED",
        )
    )


def add_check(table_name, expression, name):
    table = Base.metadata.tables[table_name]

    if any(c.name in {name, f"ck_{table_name}_{name}"} for c in table.constraints):
        return

    table.append_constraint(CheckConstraint(expression, name=name))


def register_integrity_constraints():

    unique_targets = [
        ("colleges", ["id", "university_id"]),
        ("departments", ["id", "college_id"]),
        ("categories", ["id", "university_id"]),
        ("books", ["id", "university_id"]),
        ("shelves", ["id", "library_id"]),
        ("book_copies", ["id", "book_id"]),
        ("document_pages", ["id", "document_id"]),
        ("document_images", ["id", "page_id"]),
        ("document_tables", ["id", "page_id"]),
        ("document_chunks", ["id", "document_id"]),
        ("loans", ["id", "user_id"]),
        ("users", ["id", "university_id"]),
    ]

    for table, columns in unique_targets:
        name = f"uq_integrity_{table}_{columns[1]}"
        add_unique(table, columns, name)

    relationships = [
        (
            "libraries",
            ["college_id", "university_id"],
            ["colleges.id", "colleges.university_id"],
            "fk_library_college_university",
        ),
        (
            "users",
            ["college_id", "university_id"],
            ["colleges.id", "colleges.university_id"],
            "fk_user_college_university",
        ),
        (
            "users",
            ["department_id", "college_id"],
            ["departments.id", "departments.college_id"],
            "fk_user_department_college",
        ),
        (
            "categories",
            ["parent_id", "university_id"],
            ["categories.id", "categories.university_id"],
            "fk_category_parent_university",
        ),
        (
            "books",
            ["category_id", "university_id"],
            ["categories.id", "categories.university_id"],
            "fk_book_category_university",
        ),
        (
            "book_copies",
            ["shelf_id", "library_id"],
            ["shelves.id", "shelves.library_id"],
            "fk_copy_shelf_library",
        ),
        (
            "reservations",
            ["allocated_copy_id", "book_id"],
            ["book_copies.id", "book_copies.book_id"],
            "fk_reservation_copy_book",
        ),
        (
            "documents",
            ["book_id", "university_id"],
            ["books.id", "books.university_id"],
            "fk_document_book_university",
        ),
        (
            "documents",
            ["uploaded_by", "university_id"],
            ["users.id", "users.university_id"],
            "fk_document_uploader_university",
        ),
        (
            "document_chunks",
            ["page_id", "document_id"],
            ["document_pages.id", "document_pages.document_id"],
            "fk_chunk_page_document",
        ),
        (
            "document_chunks",
            ["image_id", "page_id"],
            ["document_images.id", "document_images.page_id"],
            "fk_chunk_image_page",
        ),
        (
            "document_chunks",
            ["table_id", "page_id"],
            ["document_tables.id", "document_tables.page_id"],
            "fk_chunk_table_page",
        ),
        (
            "message_citations",
            ["chunk_id", "document_id"],
            ["document_chunks.id", "document_chunks.document_id"],
            "fk_citation_chunk_document",
        ),
        (
            "chat_sessions",
            ["user_id", "university_id"],
            ["users.id", "users.university_id"],
            "fk_chat_user_university",
        ),
        (
            "fines",
            ["loan_id", "user_id"],
            ["loans.id", "loans.user_id"],
            "fk_fine_loan_user",
        ),
    ]

    for table, local, remote, name in relationships:
        add_foreign_key(table, local, remote, name)

    add_check(
        "users",
        "college_id IS NULL OR university_id IS NOT NULL",
        "college_requires_university",
    )

    add_check(
        "users",
        "department_id IS NULL OR college_id IS NOT NULL",
        "department_requires_college",
    )

    add_check(
        "document_chunks",
        "image_id IS NULL OR page_id IS NOT NULL",
        "image_requires_page",
    )

    add_check(
        "document_chunks",
        "table_id IS NULL OR page_id IS NOT NULL",
        "table_requires_page",
    )

    add_check(
        "categories",
        "parent_id IS NULL OR parent_id <> id",
        "prevent_self_parent",
    )


def normalize_unique_constraint_names():
    for table in Base.metadata.tables.values():
        constraints = sorted(
            (item for item in table.constraints if isinstance(item, UniqueConstraint)),
            key=lambda item: tuple(item.columns.keys()),
        )

        groups = {}

        for constraint in constraints:
            groups.setdefault(str(constraint.name), []).append(constraint)

        for group in groups.values():
            if len(group) < 2:
                continue

            for constraint in group:
                columns = "_".join(constraint.columns.keys())

                constraint.name = f"uq_{table.name}_{columns}"
