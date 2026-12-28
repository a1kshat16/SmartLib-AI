from datetime import UTC, datetime
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.exceptions import (
    ConflictError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.app.models.catalogue import (
    Author,
    Book,
    Category,
    Publisher,
)
from backend.app.models.university import University
from backend.app.repositories.book_repository import (
    TABLES,
    BookRepository,
)
from backend.app.schemas.book import (
    BookAvailabilityResponse,
    BookResponse,
    normalize_isbn_pair,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.audit_service import AuditService
from backend.app.utils.isbn import normalize_isbn


class BookService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = BookRepository(db)
        self.auth = AuthorizationService(db)
        self.audit = AuditService(db)

    def response(self, book):
        data = BookResponse.model_validate(book).model_dump()

        data["authors"] = self.repository.get_authors(book.id)

        return BookResponse.model_validate(data)

    def get_target(self, actor, book_id, lock=False):
        book = self.repository.get_by_id(
            book_id,
            lock=lock,
        )

        if book is None:
            raise ResourceNotFoundError("Book not found")

        self.auth.require_university(
            actor,
            book.university_id,
        )

        return book

    def validate_relations(
        self,
        university_id,
        category_id,
        publisher_id,
        authors,
    ):
        university = self.db.get(
            University,
            university_id,
        )

        if university is None or not university.is_active:
            raise ValidationError("University unavailable")

        if category_id is not None:
            category = self.db.get(Category, category_id)

            if (
                category is None
                or not category.is_active
                or category.university_id != university_id
            ):
                raise ValidationError("Invalid university category")

        if publisher_id is not None and self.db.get(Publisher, publisher_id) is None:
            raise ValidationError("Publisher not found")

        if authors is not None:
            for author in authors:
                if self.db.get(Author, author.author_id) is None:
                    raise ValidationError("Author not found")

    def create(self, actor, payload):
        self.auth.require_permission(actor, "book.create")

        self.auth.require_university(
            actor,
            payload.university_id,
        )

        self.validate_relations(
            payload.university_id,
            payload.category_id,
            payload.publisher_id,
            payload.authors,
        )

        existing = self.repository.get_by_isbn(
            payload.university_id,
            payload.isbn10,
            payload.isbn13,
        )

        if existing is not None:
            raise ConflictError("ISBN already registered")

        values = payload.model_dump(exclude={"authors"})

        try:
            book = self.repository.create(values)

            self.repository.replace_authors(
                book.id,
                payload.authors,
            )

            self.audit.record(
                action="book.create",
                entity_type="book",
                entity_id=book.id,
                actor_id=actor.id,
                university_id=book.university_id,
                new_values=payload.model_dump(mode="json"),
            )

            response = self.response(book)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Book conflicts with existing data") from exc

    def get(self, actor, book_id):
        self.auth.require_permission(actor, "book.read")

        return self.response(self.get_target(actor, book_id))

    def list(
        self,
        actor,
        page=1,
        page_size=20,
        search=None,
        category_id=None,
        publisher_id=None,
        language=None,
        publication_year=None,
    ):
        self.auth.require_permission(actor, "book.read")

        filters = [Book.is_active.is_(True)]

        if not self.auth.is_super_admin(actor):
            self.auth.require_university(
                actor,
                actor.university_id,
            )

            filters.append(Book.university_id == actor.university_id)

        for field, value in {
            "category_id": category_id,
            "publisher_id": publisher_id,
            "publication_year": publication_year,
        }.items():
            if value is not None:
                filters.append(getattr(Book, field) == value)

        if language:
            filters.append(func.lower(Book.language) == language.lower())

        books, total = self.repository.list_books(
            filters,
            page,
            page_size,
            search,
        )

        return PaginatedResponse[BookResponse](
            items=[self.response(book) for book in books],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=ceil(total / page_size),
        )

    def lookup_isbn(self, actor, isbn, university_id=None):
        self.auth.require_permission(actor, "book.read")

        university_id = university_id or actor.university_id

        if university_id is None:
            raise ValidationError("University ID required")

        self.auth.require_university(actor, university_id)

        isbn = normalize_isbn(isbn)

        try:
            isbn10, isbn13 = normalize_isbn_pair(
                isbn if len(isbn) == 10 else None,
                isbn if len(isbn) != 10 else None,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        book = self.repository.get_by_isbn(
            university_id,
            isbn10,
            isbn13,
        )

        if book is None or book.deleted_at is not None:
            raise ResourceNotFoundError("Book not found")

        return self.response(book)

    def update(self, actor, book_id, payload):
        self.auth.require_permission(actor, "book.update")

        book = self.get_target(
            actor,
            book_id,
            lock=True,
        )

        changes = payload.model_dump(
            exclude_unset=True,
            exclude={"authors"},
        )

        for field in [
            "title",
            "language",
            "is_reference_only",
        ]:
            if field in changes and changes[field] is None:
                raise ValidationError(f"{field} cannot be null")

        self.validate_relations(
            book.university_id,
            changes.get("category_id", book.category_id),
            changes.get("publisher_id", book.publisher_id),
            payload.authors,
        )

        previous = {key: getattr(book, key) for key in changes}

        if payload.authors is not None:
            previous["authors"] = self.repository.get_authors(book.id)

        try:
            self.repository.update(book, changes)

            if payload.authors is not None:
                self.repository.replace_authors(
                    book.id,
                    payload.authors,
                )

            self.audit.record(
                action="book.update",
                entity_type="book",
                entity_id=book.id,
                actor_id=actor.id,
                university_id=book.university_id,
                previous_values=previous,
                new_values=payload.model_dump(
                    mode="json",
                    exclude_unset=True,
                ),
            )

            response = self.response(book)

            self.db.commit()

            return response

        except IntegrityError as exc:
            self.db.rollback()

            raise ConflictError("Book update conflicts with existing data") from exc

    def availability(self, actor, book_id):
        self.auth.require_permission(actor, "book.read")

        book = self.get_target(actor, book_id)

        return BookAvailabilityResponse.model_validate(
            self.repository.availability(
                book.id,
                book.university_id,
            )
        )

    def delete(self, actor, book_id):
        self.auth.require_permission(actor, "book.delete")

        book = self.get_target(
            actor,
            book_id,
            lock=True,
        )

        for table_name in [
            "book_copies",
            "documents",
            "reservations",
        ]:
            table = TABLES[table_name]

            count = self.db.scalar(
                select(func.count())
                .select_from(table)
                .where(table.c.book_id == book.id)
            )

            if count:
                raise ConflictError(f"Book has associated {table_name}")

        book.deleted_at = datetime.now(UTC)
        book.is_active = False

        self.audit.record(
            action="book.delete",
            entity_type="book",
            entity_id=book.id,
            actor_id=actor.id,
            university_id=book.university_id,
            previous_values={"is_active": True},
            new_values={"is_active": False},
        )

        self.db.commit()

        return {"message": "Book archived successfully"}
