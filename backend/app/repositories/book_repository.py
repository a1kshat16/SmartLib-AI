from sqlalchemy import case, delete, func, insert, or_, select
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.database.base import Base
from backend.app.models.catalogue import Book

TABLES = Base.metadata.tables


class BookRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, book_id, lock=False):
        statement = select(Book).where(
            Book.id == book_id,
            Book.deleted_at.is_(None),
        )

        if lock:
            statement = statement.with_for_update()

        return self.db.scalar(statement)

    def get_by_isbn(self, university_id, isbn10, isbn13):
        conditions = []

        if isbn10:
            conditions.append(Book.isbn10 == isbn10)

        if isbn13:
            conditions.append(Book.isbn13 == isbn13)

        if not conditions:
            return None

        return self.db.scalar(
            select(Book)
            .where(
                Book.university_id == university_id,
                or_(*conditions),
            )
            .limit(1)
        )

    def create(self, values):
        book = Book(**values)

        self.db.add(book)
        self.db.flush()
        self.db.refresh(book)

        return book

    def update(self, book, values):
        for key, value in values.items():
            setattr(book, key, value)

        self.db.flush()
        self.db.refresh(book)

        return book

    def replace_authors(self, book_id, authors):
        table = TABLES["book_authors"]

        self.db.execute(delete(table).where(table.c.book_id == book_id))

        for index, author in enumerate(authors, start=1):
            values = {
                "book_id": book_id,
                "author_id": author.author_id,
                "author_order": index,
            }

            if author.contribution is not None:
                values["contribution"] = author.contribution

            self.db.execute(insert(table).values(**values))

        self.db.flush()

    def get_authors(self, book_id):
        association = TABLES["book_authors"]
        authors = TABLES["authors"]

        statement = (
            select(
                association.c.author_id,
                authors.c.name,
                association.c.author_order,
                association.c.contribution,
            )
            .select_from(
                association.join(
                    authors,
                    association.c.author_id == authors.c.id,
                )
            )
            .where(association.c.book_id == book_id)
            .order_by(association.c.author_order)
        )

        return [dict(row) for row in self.db.execute(statement).mappings().all()]

    def list_books(
        self,
        filters,
        page=1,
        page_size=20,
        search=None,
    ):
        conditions = [
            Book.deleted_at.is_(None),
            *filters,
        ]

        if search:
            pattern = f"%{search.strip()}%"

            association = TABLES["book_authors"]
            authors = TABLES["authors"]

            author_matches = (
                select(association.c.book_id)
                .join(
                    authors,
                    association.c.author_id == authors.c.id,
                )
                .where(authors.c.name.ilike(pattern))
            )

            conditions.append(
                or_(
                    Book.title.ilike(pattern),
                    Book.subtitle.ilike(pattern),
                    Book.isbn10.ilike(pattern),
                    Book.isbn13.ilike(pattern),
                    Book.description.ilike(pattern),
                    Book.keywords.ilike(pattern),
                    Book.id.in_(author_matches),
                )
            )

        total = (
            self.db.scalar(select(func.count()).select_from(Book).where(*conditions))
            or 0
        )

        statement = (
            select(Book)
            .where(*conditions)
            .order_by(Book.title, Book.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        return self.db.scalars(statement).all(), total

    def availability(self, book_id, university_id):
        copies = TABLES["book_copies"]
        libraries = TABLES["libraries"]

        transfers = TABLES["book_transfers"]
        pending_transfer = (
            select(transfers.c.id)
            .where(
                transfers.c.book_copy_id == copies.c.id,
                transfers.c.status.in_(("requested", "approved")),
            )
            .exists()
        )
        effective_status = case(
            ((copies.c.status == "available") & pending_transfer, "transfer_pending"),
            else_=copies.c.status,
        )
        statement = (
            select(
                effective_status.label("status"),
                func.count().label("count"),
            )
            .select_from(
                copies.join(
                    libraries,
                    copies.c.library_id == libraries.c.id,
                )
            )
            .where(
                copies.c.book_id == book_id,
                libraries.c.university_id == university_id,
            )
            .group_by(effective_status)
        )

        counts = {str(status): count for status, count in self.db.execute(statement)}

        return {
            "book_id": book_id,
            "total_copies": sum(counts.values()),
            **counts,
        }
