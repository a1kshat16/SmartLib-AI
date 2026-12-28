from datetime import date
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

import backend.app.models  # noqa: F401
from backend.app.database.base import Base
from backend.app.utils.isbn import (
    is_valid_isbn10,
    is_valid_isbn13,
    isbn10_to_isbn13,
    isbn13_to_isbn10,
    normalize_isbn,
)

BOOKS = Base.metadata.tables["books"]
BOOK_AUTHORS = Base.metadata.tables["book_authors"]


def column_length(name):
    return BOOKS.c[name].type.length


class BookSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


def normalize_isbn_pair(isbn10, isbn13):
    if isbn10 is not None:
        isbn10 = normalize_isbn(isbn10)

        if not is_valid_isbn10(isbn10):
            raise ValueError("Invalid ISBN-10")

    if isbn13 is not None:
        isbn13 = normalize_isbn(isbn13)

        if not is_valid_isbn13(isbn13):
            raise ValueError("Invalid ISBN-13")

    if isbn10 and isbn13:
        if isbn10_to_isbn13(isbn10) != isbn13:
            raise ValueError("ISBN-10 and ISBN-13 do not match")

    elif isbn10:
        isbn13 = isbn10_to_isbn13(isbn10)

    elif isbn13 and isbn13.startswith("978"):
        isbn10 = isbn13_to_isbn10(isbn13)

    return isbn10, isbn13


class BookAuthorInput(BookSchema):
    author_id: UUID

    contribution: str | None = Field(
        default=None,
        max_length=BOOK_AUTHORS.c.contribution.type.length,
    )


class BookCreate(BookSchema):
    university_id: UUID

    category_id: UUID | None = None
    publisher_id: UUID | None = None

    title: str = Field(
        min_length=1,
        max_length=column_length("title"),
    )

    subtitle: str | None = Field(
        default=None,
        max_length=column_length("subtitle"),
    )

    isbn10: str | None = Field(default=None, max_length=30)
    isbn13: str | None = Field(default=None, max_length=30)

    edition: str | None = Field(
        default=None,
        max_length=column_length("edition"),
    )

    publication_year: int | None = Field(
        default=None,
        ge=1,
        le=date.today().year + 1,
    )

    language: str = Field(
        default="English",
        min_length=1,
        max_length=column_length("language"),
    )

    page_count: int | None = Field(default=None, gt=0)

    description: str | None = None
    keywords: str | None = Field(default=None, max_length=5000)
    cover_image: str | None = Field(default=None, max_length=500)

    dewey_decimal: str | None = Field(
        default=None,
        max_length=column_length("dewey_decimal"),
    )

    call_number: str | None = Field(
        default=None,
        max_length=column_length("call_number"),
    )

    is_reference_only: bool = False

    authors: list[BookAuthorInput] = Field(
        default_factory=list,
        max_length=100,
    )

    @field_validator("authors")
    @classmethod
    def validate_authors(cls, authors):
        identifiers = [author.author_id for author in authors]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Duplicate authors are not allowed")

        return authors

    @model_validator(mode="after")
    def validate_isbns(self):
        self.isbn10, self.isbn13 = normalize_isbn_pair(
            self.isbn10,
            self.isbn13,
        )

        return self


class BookUpdate(BookSchema):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=column_length("title"),
    )

    subtitle: str | None = Field(
        default=None,
        max_length=column_length("subtitle"),
    )

    category_id: UUID | None = None
    publisher_id: UUID | None = None

    edition: str | None = Field(
        default=None,
        max_length=column_length("edition"),
    )

    publication_year: int | None = Field(
        default=None,
        ge=1,
        le=date.today().year + 1,
    )

    language: str | None = Field(
        default=None,
        min_length=1,
        max_length=column_length("language"),
    )

    page_count: int | None = Field(default=None, gt=0)
    description: str | None = None
    keywords: str | None = Field(default=None, max_length=5000)
    cover_image: str | None = Field(default=None, max_length=500)

    dewey_decimal: str | None = Field(
        default=None,
        max_length=column_length("dewey_decimal"),
    )

    call_number: str | None = Field(
        default=None,
        max_length=column_length("call_number"),
    )

    is_reference_only: bool | None = None

    authors: list[BookAuthorInput] | None = Field(
        default=None,
        max_length=100,
    )

    @field_validator("authors")
    @classmethod
    def validate_authors(cls, authors):
        if authors is not None:
            identifiers = [author.author_id for author in authors]

            if len(identifiers) != len(set(identifiers)):
                raise ValueError("Duplicate authors are not allowed")

        return authors


class BookAuthorResponse(BookSchema):
    author_id: UUID
    name: str
    author_order: int
    contribution: str | None = None


class BookAvailabilityResponse(BookSchema):
    book_id: UUID
    total_copies: int = 0
    available: int = 0
    issued: int = 0
    reserved: int = 0
    damaged: int = 0
    lost: int = 0
    maintenance: int = 0
    in_transit: int = 0
    transfer_pending: int = 0


class BookResponse(BookSchema):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    university_id: UUID
    category_id: UUID | None = None
    publisher_id: UUID | None = None

    title: str
    subtitle: str | None = None
    isbn10: str | None = None
    isbn13: str | None = None
    edition: str | None = None
    publication_year: int | None = None
    language: str
    page_count: int | None = None
    description: str | None = None
    keywords: str | None = Field(default=None, max_length=5000)
    cover_image: str | None = Field(default=None, max_length=500)
    dewey_decimal: str | None = None
    call_number: str | None = None

    is_reference_only: bool
    is_active: bool

    authors: list[BookAuthorResponse] = Field(
        default_factory=list,
    )
