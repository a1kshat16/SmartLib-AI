from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.university import (
    InstitutionUpdate,
    LibraryCreate,
    LibraryResponse,
)
from backend.app.services.university.institution_service import (
    InstitutionService,
)

router = APIRouter(
    prefix="/libraries",
    tags=["Library Management"],
)


@router.post(
    "",
    response_model=LibraryResponse,
    status_code=201,
)
def create_resource(
    payload: LibraryCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).create(
        actor,
        "library",
        payload,
    )


@router.get(
    "",
    response_model=PaginatedResponse[LibraryResponse],
)
def list_resources(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
):
    return InstitutionService(db).list(
        actor,
        "library",
        page,
        page_size,
        search,
    )


@router.get(
    "/{resource_id}",
    response_model=LibraryResponse,
)
def get_resource(
    resource_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).get(
        actor,
        "library",
        resource_id,
    )


@router.patch(
    "/{resource_id}",
    response_model=LibraryResponse,
)
def update_resource(
    resource_id: UUID,
    payload: InstitutionUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).update(
        actor,
        "library",
        resource_id,
        payload,
    )
