from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response

from backend.app.core.dependencies import CurrentUser, DatabaseSession
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.user import (
    UserCreate,
    UserResponse,
    UserRoleUpdate,
    UserStatusUpdate,
    UserUpdate,
)
from backend.app.services.auth.user_service import UserService

router = APIRouter(prefix="/users", tags=["User Management"])


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: UserCreate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return UserService(db).create_user(actor, payload)


@router.get("", response_model=PaginatedResponse[UserResponse])
def list_users(
    actor: CurrentUser,
    db: DatabaseSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    role: Literal["super_admin", "university_admin", "librarian", "student", "faculty"]
    | None = None,
):
    return UserService(db).list_users(actor, page, page_size, search, role)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return UserService(db).get_user(actor, user_id)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: UUID,
    payload: UserUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return UserService(db).update_user(actor, user_id, payload)


@router.patch("/{user_id}/status", response_model=UserResponse)
def change_status(
    user_id: UUID,
    payload: UserStatusUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return UserService(db).change_status(actor, user_id, payload.status)


@router.put("/{user_id}/role", response_model=UserResponse)
def change_role(
    user_id: UUID,
    payload: UserRoleUpdate,
    actor: CurrentUser,
    db: DatabaseSession,
):
    return UserService(db).change_role(actor, user_id, payload.role)


@router.delete(
    "/{user_id}",
    status_code=204,
    response_class=Response,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator permission required or protected account"},
        404: {"description": "Member not found or already removed"},
        409: {"description": "Outstanding library obligations"},
    },
)
def remove_user(
    user_id: UUID,
    actor: CurrentUser,
    db: DatabaseSession,
):
    UserService(db).remove_user(actor, user_id)
    return Response(status_code=204)
