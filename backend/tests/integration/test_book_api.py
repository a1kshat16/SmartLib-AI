from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from backend.tests.integration import (
    test_catalogue_api as catalogue,
)
from backend.tests.integration import (
    test_management_api as management,
)

context = management.context
request = management.request
assert_status = management.assert_status
TABLES = management.TABLES


def book_payload(context, **changes):
    payload = {
        "university_id": str(context["university_a"]),
        "title": f"Integration Book {uuid4().hex[:8]}",
        "language": "English",
        "publication_year": 2025,
        "page_count": 300,
        "description": "Integration testing book",
    }

    payload.update(changes)

    return payload


def create_book(context, role="librarian", **changes):
    response = request(
        context,
        "POST",
        "/books",
        role=role,
        json=book_payload(context, **changes),
    )

    assert_status(response, 201)

    return response.json()


def test_unauthenticated_books_denied(context):
    response = context["client"].get("/api/v1/books")

    assert_status(response, 401)


def test_student_can_list_books(context):
    response = request(
        context,
        "GET",
        "/books",
        role="student",
    )

    assert_status(response, 200)


def test_librarian_can_create_book(context):
    book = create_book(context)

    assert book["language"] == "English"
    assert book["page_count"] == 300
    assert book["is_active"] is True


def test_student_cannot_create_book(context):
    response = request(
        context,
        "POST",
        "/books",
        role="student",
        json=book_payload(context),
    )

    assert_status(response, 403)


def test_create_book_without_isbn(context):
    book = create_book(context)

    assert book["isbn10"] is None
    assert book["isbn13"] is None


def test_create_book_with_isbn10(context):
    book = create_book(
        context,
        isbn10="0-306-40615-2",
    )

    assert book["isbn10"] == "0306406152"
    assert book["isbn13"] == "9780306406157"


def test_create_book_with_isbn13(context):
    book = create_book(
        context,
        isbn13="9780306406157",
    )

    assert book["isbn10"] == "0306406152"


def test_invalid_isbn_rejected(context):
    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            isbn13="9780306406158",
        ),
    )

    assert_status(response, 422)


def test_duplicate_isbn_rejected(context):
    create_book(
        context,
        isbn10="0306406152",
    )

    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            isbn13="9780306406157",
        ),
    )

    assert_status(response, 409)


def test_same_isbn_different_universities(context):
    first = create_book(
        context,
        isbn13="9780306406157",
    )

    second = create_book(
        context,
        role="super_admin",
        university_id=str(context["university_b"]),
        isbn13="9780306406157",
    )

    assert first["id"] != second["id"]


def test_multiple_book_authors(context):
    first = catalogue.create_author(context)
    second = catalogue.create_author(context)

    book = create_book(
        context,
        authors=[
            {"author_id": first["id"]},
            {"author_id": second["id"]},
        ],
    )

    assert len(book["authors"]) == 2

    assert book["authors"][0]["author_id"] == first["id"]
    assert book["authors"][1]["author_id"] == second["id"]

    assert book["authors"][0]["author_order"] == 1
    assert book["authors"][1]["author_order"] == 2


def test_unknown_author_rejected(context):
    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            authors=[{"author_id": str(uuid4())}],
        ),
    )

    assert_status(response, 400)


def test_duplicate_author_rejected(context):
    author = catalogue.create_author(context)

    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            authors=[
                {"author_id": author["id"]},
                {"author_id": author["id"]},
            ],
        ),
    )

    assert_status(response, 422)


def test_book_publisher_association(context):
    publisher = catalogue.create_publisher(context)

    book = create_book(
        context,
        publisher_id=publisher["id"],
    )

    assert book["publisher_id"] == publisher["id"]


def test_unknown_publisher_rejected(context):
    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            publisher_id=str(uuid4()),
        ),
    )

    assert_status(response, 400)


def test_book_category_association(context):
    category = catalogue.create_category(context)

    book = create_book(
        context,
        category_id=category["id"],
    )

    assert book["category_id"] == category["id"]


def test_foreign_category_rejected(context):
    category = catalogue.create_category(
        context,
        university_id=context["university_b"],
        role="super_admin",
    )

    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            category_id=category["id"],
        ),
    )

    assert_status(response, 400)


def test_cross_university_creation_denied(context):
    response = request(
        context,
        "POST",
        "/books",
        json=book_payload(
            context,
            university_id=str(context["university_b"]),
        ),
    )

    assert_status(response, 403)


def test_book_details(context):
    book = create_book(context)

    response = request(
        context,
        "GET",
        f"/books/{book['id']}",
        role="student",
    )

    assert_status(response, 200)

    assert response.json()["id"] == book["id"]


def test_book_not_found(context):
    response = request(
        context,
        "GET",
        f"/books/{uuid4()}",
    )

    assert_status(response, 404)


def test_cross_university_book_read_denied(context):
    book = create_book(
        context,
        role="super_admin",
        university_id=str(context["university_b"]),
    )

    response = request(
        context,
        "GET",
        f"/books/{book['id']}",
    )

    assert_status(response, 403)


def test_book_list_tenant_isolation(context):
    local = create_book(context)

    foreign = create_book(
        context,
        role="super_admin",
        university_id=str(context["university_b"]),
    )

    response = request(
        context,
        "GET",
        "/books?page_size=100",
        role="student",
    )

    assert_status(response, 200)

    identifiers = {book["id"] for book in response.json()["items"]}

    assert local["id"] in identifiers
    assert foreign["id"] not in identifiers


@pytest.mark.parametrize(
    "field,value",
    [
        ("title", "Unique Quantum Computing Book"),
        ("description", "Specialized Quantum Description"),
        ("keywords", "quantum-unique-keyword"),
    ],
)
def test_book_text_search(context, field, value):
    book = create_book(
        context,
        **{field: value},
    )

    response = request(
        context,
        "GET",
        "/books",
        params={"search": value},
    )

    assert_status(response, 200)

    assert any(item["id"] == book["id"] for item in response.json()["items"])


def test_book_author_search(context):
    author = catalogue.create_author(context)

    book = create_book(
        context,
        authors=[{"author_id": author["id"]}],
    )

    response = request(
        context,
        "GET",
        "/books",
        params={"search": author["name"]},
    )

    assert_status(response, 200)

    assert any(item["id"] == book["id"] for item in response.json()["items"])


def test_book_language_filter(context):
    english = create_book(context, language="English")
    hindi = create_book(context, language="Hindi")

    response = request(
        context,
        "GET",
        "/books",
        params={"language": "hindi"},
    )

    assert_status(response, 200)

    identifiers = {item["id"] for item in response.json()["items"]}

    assert hindi["id"] in identifiers
    assert english["id"] not in identifiers


def test_book_year_filter(context):
    first = create_book(
        context,
        publication_year=2024,
    )

    second = create_book(
        context,
        publication_year=2025,
    )

    response = request(
        context,
        "GET",
        "/books",
        params={"publication_year": 2025},
    )

    assert_status(response, 200)

    identifiers = {item["id"] for item in response.json()["items"]}

    assert second["id"] in identifiers
    assert first["id"] not in identifiers


def test_book_pagination(context):
    create_book(context)
    create_book(context)

    response = request(
        context,
        "GET",
        "/books?page=1&page_size=1",
    )

    assert_status(response, 200)

    assert len(response.json()["items"]) == 1
    assert response.json()["total"] >= 2


def test_isbn_lookup(context):
    book = create_book(
        context,
        isbn13="9780306406157",
    )

    response = request(
        context,
        "GET",
        "/books/isbn/0-306-40615-2",
        role="student",
    )

    assert_status(response, 200)

    assert response.json()["id"] == book["id"]


def test_invalid_isbn_lookup(context):
    response = request(
        context,
        "GET",
        "/books/isbn/123456",
    )

    assert_status(response, 400)


def test_book_update(context):
    book = create_book(context)

    response = request(
        context,
        "PATCH",
        f"/books/{book['id']}",
        json={
            "title": "Updated Book",
            "keywords": "AI, ML, Data Science",
        },
    )

    assert_status(response, 200)

    assert response.json()["title"] == "Updated Book"
    assert response.json()["keywords"] == "AI, ML, Data Science"


def test_student_cannot_update_book(context):
    book = create_book(context)

    response = request(
        context,
        "PATCH",
        f"/books/{book['id']}",
        role="student",
        json={"title": "Unauthorized Update"},
    )

    assert_status(response, 403)


def test_book_author_replacement(context):
    first = catalogue.create_author(context)
    second = catalogue.create_author(context)

    book = create_book(
        context,
        authors=[{"author_id": first["id"]}],
    )

    response = request(
        context,
        "PATCH",
        f"/books/{book['id']}",
        json={
            "authors": [
                {"author_id": second["id"]},
            ],
        },
    )

    assert_status(response, 200)

    authors = response.json()["authors"]

    assert len(authors) == 1
    assert authors[0]["author_id"] == second["id"]


def test_book_availability_without_copies(context):
    book = create_book(context)

    response = request(
        context,
        "GET",
        f"/books/{book['id']}/availability",
    )

    assert_status(response, 200)

    assert response.json()["total_copies"] == 0
    assert response.json()["available"] == 0


def test_reference_only_book(context):
    book = create_book(
        context,
        is_reference_only=True,
    )

    assert book["is_reference_only"] is True


def test_book_soft_delete(context):
    book = create_book(context)

    response = request(
        context,
        "DELETE",
        f"/books/{book['id']}",
    )

    assert_status(response, 200)

    response = request(
        context,
        "GET",
        f"/books/{book['id']}",
    )

    assert_status(response, 404)

    table = TABLES["books"]

    record = (
        context["db"]
        .execute(select(table).where(table.c.id == UUID(book["id"])))
        .mappings()
        .one()
    )

    assert record["deleted_at"] is not None
    assert record["is_active"] is False


def test_student_cannot_delete_book(context):
    book = create_book(context)

    response = request(
        context,
        "DELETE",
        f"/books/{book['id']}",
        role="student",
    )

    assert_status(response, 403)


def test_book_creation_audit(context):
    book = create_book(context)

    audit = TABLES["audit_logs"]

    entity_id = (
        UUID(book["id"]) if audit.c.entity_id.type.python_type is UUID else book["id"]
    )

    record = (
        context["db"]
        .execute(
            select(audit).where(
                audit.c.action == "book.create",
                audit.c.entity_id == entity_id,
            )
        )
        .mappings()
        .first()
    )

    assert record is not None
    assert record["actor_id"] == context["librarian"]
    assert record["university_id"] == context["university_a"]
    assert record["is_successful"] is True
