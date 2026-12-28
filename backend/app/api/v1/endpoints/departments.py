from uuid import UUID

from fastapi import APIRouter, Query

from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.university import (
    DepartmentCreate,
    DepartmentResponse,
    InstitutionUpdate,
)
from backend.app.services.university.institution_service import (
    InstitutionService,
)

router = APIRouter(
    prefix="/departments",
    tags=["Department Management"],
)


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=201,
)
def create_resource(
    payload: DepartmentCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).create(
        actor,
        "department",
        payload,
    )


@router.get(
    "",
    response_model=PaginatedResponse[DepartmentResponse],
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
        "department",
        page,
        page_size,
        search,
    )


@router.get(
    "/{resource_id}",
    response_model=DepartmentResponse,
)
def get_resource(
    resource_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).get(
        actor,
        "department",
        resource_id,
    )


@router.patch(
    "/{resource_id}",
    response_model=DepartmentResponse,
)
def update_resource(
    resource_id: UUID,
    payload: InstitutionUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return InstitutionService(db).update(
        actor,
        "department",
        resource_id,
        payload,
    )
