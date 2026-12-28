import pytest

from backend.app.utils.isbn import (
    is_valid_isbn10,
    is_valid_isbn13,
    isbn10_to_isbn13,
    isbn13_to_isbn10,
    normalize_isbn,
    validate_isbn,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("0-306-40615-2", "0306406152"),
        ("978 0 306 40615 7", "9780306406157"),
        ("0-8044-2957-x", "080442957X"),
    ],
)
def test_normalize_isbn(raw, expected):
    assert normalize_isbn(raw) == expected


@pytest.mark.parametrize(
    "isbn",
    [
        "0306406152",
        "080442957X",
        "0131103628",
    ],
)
def test_valid_isbn10(isbn):
    assert is_valid_isbn10(isbn)


@pytest.mark.parametrize(
    "isbn",
    [
        "0306406153",
        "123",
        "ABCDEFGHIJ",
        "X306406152",
    ],
)
def test_invalid_isbn10(isbn):
    assert not is_valid_isbn10(isbn)


@pytest.mark.parametrize(
    "isbn",
    [
        "9780306406157",
        "9780131103627",
        "9783161484100",
    ],
)
def test_valid_isbn13(isbn):
    assert is_valid_isbn13(isbn)


@pytest.mark.parametrize(
    "isbn",
    [
        "9780306406158",
        "1234567890123",
        "978030640615",
        "978030640615X",
    ],
)
def test_invalid_isbn13(isbn):
    assert not is_valid_isbn13(isbn)


def test_validate_isbn10():
    assert validate_isbn("0-306-40615-2") == "0306406152"


def test_validate_isbn13():
    assert validate_isbn("978-0-306-40615-7") == "9780306406157"


def test_validate_invalid_isbn():
    with pytest.raises(ValueError):
        validate_isbn("invalid")


def test_isbn10_to_isbn13():
    assert isbn10_to_isbn13("0306406152") == "9780306406157"


def test_isbn13_to_isbn10():
    assert isbn13_to_isbn10("9780306406157") == "0306406152"


def test_conversion_with_x_checksum():
    original = "080442957X"

    converted = isbn10_to_isbn13(original)

    assert isbn13_to_isbn10(converted) == original


def test_invalid_isbn10_conversion():
    with pytest.raises(ValueError):
        isbn10_to_isbn13("123")


def test_invalid_isbn13_conversion():
    with pytest.raises(ValueError):
        isbn13_to_isbn10("123")


def test_979_isbn_conversion_rejected():
    isbn = "9791090636071"

    assert is_valid_isbn13(isbn)

    with pytest.raises(ValueError):
        isbn13_to_isbn10(isbn)
