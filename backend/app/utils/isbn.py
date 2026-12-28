import re


def normalize_isbn(value: str) -> str:
    return re.sub(r"[-\s]", "", value).upper()


def is_valid_isbn10(value: str) -> bool:
    isbn = normalize_isbn(value)

    if not re.fullmatch(r"[0-9]{9}[0-9X]", isbn):
        return False

    total = 0

    for index, character in enumerate(isbn):
        digit = 10 if character == "X" else int(character)
        total += (10 - index) * digit

    return total % 11 == 0


def is_valid_isbn13(value: str) -> bool:
    isbn = normalize_isbn(value)

    if not re.fullmatch(r"97[89][0-9]{10}", isbn):
        return False

    total = sum(
        int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(isbn)
    )

    return total % 10 == 0


def validate_isbn(value: str) -> str:
    isbn = normalize_isbn(value)

    if is_valid_isbn10(isbn):
        return isbn

    if is_valid_isbn13(isbn):
        return isbn

    raise ValueError("Invalid ISBN checksum or format")


def isbn10_to_isbn13(value: str) -> str:
    isbn = normalize_isbn(value)

    if not is_valid_isbn10(isbn):
        raise ValueError("Invalid ISBN-10")

    prefix = "978" + isbn[:9]

    total = sum(
        int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(prefix)
    )

    checksum = (10 - total % 10) % 10

    return prefix + str(checksum)


def isbn13_to_isbn10(value: str) -> str:
    isbn = normalize_isbn(value)

    if not is_valid_isbn13(isbn):
        raise ValueError("Invalid ISBN-13")

    if not isbn.startswith("978"):
        raise ValueError("Only 978-prefixed ISBN-13 can convert to ISBN-10")

    prefix = isbn[3:12]

    total = sum(int(digit) * (10 - index) for index, digit in enumerate(prefix))

    checksum = (11 - total % 11) % 11

    last_digit = "X" if checksum == 10 else str(checksum)

    return prefix + last_digit
