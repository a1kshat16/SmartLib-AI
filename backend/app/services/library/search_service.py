from math import ceil

from sqlalchemy import case, func, literal_column, or_, select

from backend.app.schemas.library_operations import SearchResult
from backend.app.services.circulation.operations import Operations


class SearchService(Operations):
    def search(
        self,
        actor,
        q,
        library_id,
        category_id,
        language,
        year_from,
        year_to,
        available_only,
        page,
        page_size,
    ):
        self.auth.require_permission(actor, "book.read")
        book = self.repository.table("books")
        copies = self.repository.table("book_copies")
        libraries = self.repository.table("libraries")
        transfers = self.repository.table("book_transfers")
        loans = self.repository.table("loans")
        association = self.repository.table("book_authors")
        authors = self.repository.table("authors")
        filters = [book.c.deleted_at.is_(None), book.c.is_active.is_(True)]
        if not self.auth.is_super_admin(actor):
            self.auth.require_university(actor, actor.university_id)
            filters.append(book.c.university_id == actor.university_id)
        copy_filters = [
            copies.c.book_id == book.c.id,
            libraries.c.university_id == book.c.university_id,
            libraries.c.is_active.is_(True),
        ]
        if library_id:
            library = self.library(actor, library_id)
            filters.append(book.c.university_id == library["university_id"])
            copy_filters.append(copies.c.library_id == library_id)
        total_copies = (
            select(func.count())
            .select_from(copies.join(libraries, copies.c.library_id == libraries.c.id))
            .where(*copy_filters)
            .correlate(book)
            .scalar_subquery()
        )
        active_transfer = (
            select(transfers.c.id)
            .where(
                transfers.c.book_copy_id == copies.c.id,
                transfers.c.status.in_(("requested", "approved", "in_transit")),
            )
            .exists()
        )
        active_loan = (
            select(loans.c.id)
            .where(
                loans.c.book_copy_id == copies.c.id,
                loans.c.status.in_(("active", "overdue")),
            )
            .exists()
        )
        available = (
            select(func.count())
            .select_from(copies.join(libraries, copies.c.library_id == libraries.c.id))
            .where(
                *copy_filters,
                copies.c.status == "available",
                ~active_transfer,
                ~active_loan,
            )
            .correlate(book)
            .scalar_subquery()
        )
        if library_id:
            filters.append(total_copies > 0)
        if available_only:
            filters.append(available > 0)
        if category_id:
            filters.append(book.c.category_id == category_id)
        if language:
            filters.append(func.lower(book.c.language) == language.strip().lower())
        if year_from is not None:
            filters.append(book.c.publication_year >= year_from)
        if year_to is not None:
            filters.append(book.c.publication_year <= year_to)
        relevance = case((book.c.id.is_not(None), 0.0), else_=0.0)
        if q and q.strip():
            term = q.strip()
            # Escape SQL wildcard characters so arbitrary user input cannot become a wildcard.
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            author_match = (
                select(association.c.book_id)
                .join(authors, authors.c.id == association.c.author_id)
                .where(
                    association.c.book_id == book.c.id,
                    authors.c.name.ilike(pattern, escape="\\"),
                )
                .exists()
            )
            text = func.concat_ws(
                " ", book.c.title, book.c.subtitle, book.c.description, book.c.keywords
            )
            vector = func.to_tsvector(literal_column("'simple'::regconfig"), text)
            query = func.plainto_tsquery(literal_column("'simple'::regconfig"), term)
            similarity = func.similarity(func.lower(book.c.title), term.lower())
            isbn = term.replace("-", "").replace(" ", "").upper()
            exact_isbn = or_(book.c.isbn10 == isbn, book.c.isbn13 == isbn)
            filters.append(
                or_(
                    vector.op("@@")(query),
                    similarity >= 0.25,
                    book.c.title.ilike(pattern, escape="\\"),
                    author_match,
                    exact_isbn,
                )
            )
            relevance = (
                case(
                    (exact_isbn, 10.0),
                    (func.lower(book.c.title) == term.lower(), 5.0),
                    else_=0.0,
                )
                + func.ts_rank(vector, query)
                + similarity
                + case((author_match, 1.0), else_=0.0)
            )
        total = (
            self.db.scalar(select(func.count()).select_from(book).where(*filters)) or 0
        )
        fields = [
            book.c[name]
            for name in (
                "id",
                "university_id",
                "title",
                "subtitle",
                "isbn10",
                "isbn13",
                "language",
                "publication_year",
                "category_id",
                "publisher_id",
                "is_reference_only",
            )
        ]
        rows = (
            self.db.execute(
                select(
                    *fields,
                    total_copies.label("total_copies"),
                    available.label("available_copies"),
                    relevance.label("relevance"),
                )
                .where(*filters)
                .order_by(relevance.desc(), book.c.title, book.c.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .mappings()
            .all()
        )
        by_book = {}
        if rows:
            for book_id, name in self.db.execute(
                select(association.c.book_id, authors.c.name)
                .join(authors, authors.c.id == association.c.author_id)
                .where(association.c.book_id.in_([row["id"] for row in rows]))
                .order_by(association.c.book_id, association.c.author_order)
            ):
                by_book.setdefault(book_id, []).append(name)
        return {
            "items": [
                SearchResult.model_validate(
                    {**dict(row), "authors": by_book.get(row["id"], [])}
                )
                for row in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": ceil(total / page_size),
        }
