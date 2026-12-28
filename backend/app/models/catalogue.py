from datetime import date
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.mixins import (
    SoftDeleteMixin,
    TimestampMixin,
    UUIDMixin,
)


class Author(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "authors"

    name: Mapped[str] = mapped_column(String(250), nullable=False, index=True)

    biography: Mapped[str | None] = mapped_column(Text)
    nationality: Mapped[str | None] = mapped_column(String(100))
    birth_date: Mapped[date | None] = mapped_column(Date)
    website: Mapped[str | None] = mapped_column(String(500))


class Publisher(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "publishers"

    name: Mapped[str] = mapped_column(String(250), nullable=False, index=True)

    country: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    website: Mapped[str | None] = mapped_column(String(500))
    email: Mapped[str | None] = mapped_column(String(250))
    phone: Mapped[str | None] = mapped_column(String(30))


class Category(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "categories"

    __table_args__ = (
        UniqueConstraint("university_id", "code"),
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="category_not_own_parent",
        ),
    )

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        index=True,
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)

    code: Mapped[str] = mapped_column(String(50), nullable=False)

    description: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Book(
    UUIDMixin,
    TimestampMixin,
    SoftDeleteMixin,
    Base,
):
    __tablename__ = "books"

    __table_args__ = (
        UniqueConstraint("university_id", "isbn13"),
        UniqueConstraint("university_id", "isbn10"),
        CheckConstraint(
            "page_count IS NULL OR page_count > 0",
            name="positive_page_count",
        ),
        CheckConstraint(
            "publication_year IS NULL OR publication_year BETWEEN 1 AND 9999",
            name="valid_publication_year",
        ),
    )

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    category_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        index=True,
    )

    publisher_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publishers.id", ondelete="SET NULL"),
        index=True,
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)

    subtitle: Mapped[str | None] = mapped_column(String(500))

    isbn10: Mapped[str | None] = mapped_column(String(10))
    isbn13: Mapped[str | None] = mapped_column(String(13))

    edition: Mapped[str | None] = mapped_column(String(50))
    publication_year: Mapped[int | None] = mapped_column(Integer)

    language: Mapped[str] = mapped_column(String(30), default="en", nullable=False)

    page_count: Mapped[int | None] = mapped_column(Integer)

    description: Mapped[str | None] = mapped_column(Text)
    keywords: Mapped[str | None] = mapped_column(Text)

    cover_image: Mapped[str | None] = mapped_column(String(500))

    dewey_decimal: Mapped[str | None] = mapped_column(String(50))
    call_number: Mapped[str | None] = mapped_column(String(100))

    is_reference_only: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BookAuthor(TimestampMixin, Base):
    __tablename__ = "book_authors"

    __table_args__ = (
        CheckConstraint(
            "author_order > 0",
            name="positive_author_order",
        ),
        UniqueConstraint("book_id", "author_order"),
    )

    book_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.id", ondelete="CASCADE"),
        primary_key=True,
    )

    author_id: Mapped[UUID] = mapped_column(
        ForeignKey("authors.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )

    author_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    contribution: Mapped[str] = mapped_column(
        String(50), default="author", nullable=False
    )
