from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.catalogue import (
    PublisherCreate,
    PublisherResponse,
    PublisherUpdate,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.library.catalogue_service import (
    CatalogueService,
)

router = APIRouter(
    prefix="/publishers",
    tags=["Publisher Management"],
)


@router.post(
    "",
    response_model=PublisherResponse,
    status_code=201,
)
def create_resource(
    payload: PublisherCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return CatalogueService(db).create(
        actor,
        "publisher",
        payload,
    )


@router.get(
    "",
    response_model=PaginatedResponse[PublisherResponse],
)
def list_resources(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
):
    return CatalogueService(db).list(
        actor,
        "publisher",
        page,
        page_size,
        search,
    )


@router.get(
    "/{resource_id}",
    response_model=PublisherResponse,
)
def get_resource(
    resource_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return CatalogueService(db).get(
        actor,
        "publisher",
        resource_id,
    )


@router.patch(
    "/{resource_id}",
    response_model=PublisherResponse,
)
def update_resource(
    resource_id: UUID,
    payload: PublisherUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return CatalogueService(db).update(
        actor,
        "publisher",
        resource_id,
        payload,
    )
