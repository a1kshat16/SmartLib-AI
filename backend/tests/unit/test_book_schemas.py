from uuid import uuid4

import pytest
from pydantic import ValidationError

from backend.app.schemas.book import (
    BookAvailabilityResponse,
    BookCreate,
    BookUpdate,
)


def make_book(**changes):
    values = {
        "university_id": uuid4(),
        "title": "Artificial Intelligence",
    }

    values.update(changes)

    return BookCreate(**values)


def test_valid_book():
    book = make_book()

    assert book.title == "Artificial Intelligence"


def test_default_language():
    assert make_book().language == "English"


def test_isbn_optional():
    book = make_book()

    assert book.isbn10 is None
    assert book.isbn13 is None


def test_isbn10_conversion():
    book = make_book(isbn10="0-306-40615-2")

    assert book.isbn10 == "0306406152"
    assert book.isbn13 == "9780306406157"


def test_isbn13_conversion():
    book = make_book(isbn13="978-0-306-40615-7")

    assert book.isbn10 == "0306406152"
    assert book.isbn13 == "9780306406157"


def test_979_isbn():
    book = make_book(isbn13="9791090636071")

    assert book.isbn10 is None


def test_matching_isbns():
    book = make_book(
        isbn10="0306406152",
        isbn13="9780306406157",
    )

    assert book.isbn10 == "0306406152"


def test_mismatched_isbns():
    with pytest.raises(ValidationError):
        make_book(
            isbn10="0306406152",
            isbn13="9780131103627",
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("isbn10", "0306406153"),
        ("isbn13", "9780306406158"),
        ("title", ""),
        ("title", "   "),
        ("page_count", 0),
        ("page_count", -10),
        ("publication_year", 0),
        ("publication_year", 9999),
    ],
)
def test_invalid_book_fields(field, value):
    with pytest.raises(ValidationError):
        make_book(**{field: value})


def test_multiple_authors():
    book = make_book(
        authors=[
            {"author_id": uuid4()},
            {"author_id": uuid4()},
        ]
    )

    assert len(book.authors) == 2


def test_duplicate_authors():
    author_id = uuid4()

    with pytest.raises(ValidationError):
        make_book(
            authors=[
                {"author_id": author_id},
                {"author_id": author_id},
            ]
        )


def test_reference_book():
    book = make_book(is_reference_only=True)

    assert book.is_reference_only is True


def test_book_update():
    data = BookUpdate(title="Updated Book")

    assert data.title == "Updated Book"


def test_update_ownership_rejected():
    with pytest.raises(ValidationError):
        BookUpdate(university_id=uuid4())


def test_update_isbn_rejected():
    with pytest.raises(ValidationError):
        BookUpdate(isbn13="9780306406157")


def test_availability_defaults():
    availability = BookAvailabilityResponse(book_id=uuid4())

    assert availability.total_copies == 0
    assert availability.available == 0


def test_availability_counts():
    availability = BookAvailabilityResponse(
        book_id=uuid4(),
        total_copies=10,
        available=7,
        issued=3,
    )

    assert availability.available == 7
    assert availability.issued == 3
