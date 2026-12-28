from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.book import (
    BookAvailabilityResponse,
    BookCreate,
    BookResponse,
    BookUpdate,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.library.book_service import BookService

router = APIRouter(
    prefix="/books",
    tags=["Book Management"],
)


@router.post(
    "",
    response_model=BookResponse,
    status_code=201,
)
def create_book(
    payload: BookCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BookService(db).create(actor, payload)


@router.get(
    "",
    response_model=PaginatedResponse[BookResponse],
)
def list_books(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    category_id: UUID | None = None,
    publisher_id: UUID | None = None,
    language: str | None = Query(default=None, max_length=100),
    publication_year: int | None = Query(default=None, ge=1),
):
    return BookService(db).list(
        actor,
        page,
        page_size,
        search,
        category_id,
        publisher_id,
        language,
        publication_year,
    )


@router.get(
    "/isbn/{isbn}",
    response_model=BookResponse,
)
def lookup_isbn(
    isbn: str,
    actor: CurrentUser,
    db: DatabaseSession,
    university_id: UUID | None = None,
):
    return BookService(db).lookup_isbn(
        actor,
        isbn,
        university_id,
    )


@router.get(
    "/{book_id}",
    response_model=BookResponse,
)
def get_book(
    book_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BookService(db).get(actor, book_id)


@router.patch(
    "/{book_id}",
    response_model=BookResponse,
)
def update_book(
    book_id: UUID,
    payload: BookUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BookService(db).update(
        actor,
        book_id,
        payload,
    )


@router.delete("/{book_id}")
def delete_book(
    book_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BookService(db).delete(actor, book_id)


@router.get(
    "/{book_id}/availability",
    response_model=BookAvailabilityResponse,
)
def book_availability(
    book_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return BookService(db).availability(
        actor,
        book_id,
    )
