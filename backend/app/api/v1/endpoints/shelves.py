from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.inventory import (
    ShelfCreate,
    ShelfResponse,
    ShelfStatusUpdate,
    ShelfUpdate,
)
from backend.app.services.library.inventory_service import (
    InventoryService,
)

router = APIRouter(
    prefix="/shelves",
    tags=["Shelf Management"],
)


@router.post(
    "",
    response_model=ShelfResponse,
    status_code=201,
)
def create_shelf(
    payload: ShelfCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).create_shelf(
        actor,
        payload,
    )


@router.get(
    "",
    response_model=PaginatedResponse[ShelfResponse],
)
def list_shelves(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    library_id: UUID | None = None,
    search: str | None = Query(None, max_length=100),
    is_active: bool | None = None,
):
    return InventoryService(db).list_shelves(
        actor,
        page=page,
        page_size=page_size,
        library_id=library_id,
        search=search,
        is_active=is_active,
    )


@router.get(
    "/{shelf_id}",
    response_model=ShelfResponse,
)
def get_shelf(
    shelf_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).get_shelf(
        actor,
        shelf_id,
    )


@router.patch(
    "/{shelf_id}",
    response_model=ShelfResponse,
)
def update_shelf(
    shelf_id: UUID,
    payload: ShelfUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).update_shelf(
        actor,
        shelf_id,
        payload,
    )


@router.patch(
    "/{shelf_id}/status",
    response_model=ShelfResponse,
)
def change_shelf_status(
    shelf_id: UUID,
    payload: ShelfStatusUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InventoryService(db).change_shelf_status(
        actor,
        shelf_id,
        payload,
    )
