from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.models.enums import BookCopyStatus
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.inventory import (
    BookCopyCreate,
    BookCopyLocationUpdate,
    BookCopyResponse,
    BookCopyStatusUpdate,
    BookCopyUpdate,
    InventoryInspection,
)
from backend.app.services.library.inventory_service import (
    InventoryService,
)

router = APIRouter(
    prefix="/book-copies",
    tags=["Physical Inventory"],
)


@router.post(
    "",
    response_model=BookCopyResponse,
    status_code=201,
)
def create_copy(
    payload: BookCopyCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).create_copy(
        actor,
        payload,
    )


@router.get(
    "",
    response_model=PaginatedResponse[BookCopyResponse],
)
def list_copies(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    library_id: UUID | None = None,
    book_id: UUID | None = None,
    shelf_id: UUID | None = None,
    status: BookCopyStatus | None = None,
    search: str | None = Query(None, max_length=100),
):
    return InventoryService(db).list_copies(
        actor,
        page=page,
        page_size=page_size,
        library_id=library_id,
        book_id=book_id,
        shelf_id=shelf_id,
        status=status,
        search=search,
    )


@router.get(
    "/barcode/{barcode}",
    response_model=BookCopyResponse,
)
def lookup_barcode(
    barcode: str,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).lookup_copy(
        actor,
        "barcode",
        barcode,
    )


@router.get(
    "/accession/{number}",
    response_model=BookCopyResponse,
)
def lookup_accession(
    number: str,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).lookup_copy(
        actor,
        "accession_number",
        number,
    )


@router.get(
    "/{copy_id}",
    response_model=BookCopyResponse,
)
def get_copy(
    copy_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).get_copy(
        actor,
        copy_id,
    )


@router.patch(
    "/{copy_id}",
    response_model=BookCopyResponse,
)
def update_copy(
    copy_id: UUID,
    payload: BookCopyUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).update_copy(
        actor,
        copy_id,
        payload,
    )


@router.patch(
    "/{copy_id}/status",
    response_model=BookCopyResponse,
)
def change_copy_status(
    copy_id: UUID,
    payload: BookCopyStatusUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).change_copy_status(
        actor,
        copy_id,
        payload,
    )


@router.patch(
    "/{copy_id}/location",
    response_model=BookCopyResponse,
)
def relocate_copy(
    copy_id: UUID,
    payload: BookCopyLocationUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).relocate_copy(
        actor,
        copy_id,
        payload,
    )


@router.post(
    "/{copy_id}/inspect",
    response_model=BookCopyResponse,
)
def inspect_copy(
    copy_id: UUID,
    payload: InventoryInspection,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).inspect_copy(
        actor,
        copy_id,
        payload,
    )
