from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from backend.app.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
)
from backend.app.core.security import decode_token
from backend.app.database.session import get_db
from backend.app.models.user import User
from backend.app.repositories.role_repository import RoleRepository
from backend.app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]


def get_current_user(
    db: DatabaseSession,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> User:
    if credentials is None:
        raise AuthenticationError()

    try:
        payload = decode_token(
            credentials.credentials,
            expected_type="access",
        )

        user_id = UUID(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
        raise AuthenticationError() from exc

    user = UserRepository(db).get_by_id(user_id)

    if user is None or not user.is_active:
        raise AuthenticationError("Account unavailable")

    return user


CurrentUser = Annotated[
    User,
    Depends(get_current_user),
]


def require_permission(permission: str):
    def dependency(
        user: CurrentUser,
        db: DatabaseSession,
    ) -> User:
        repository = RoleRepository(db)

        if not repository.has_permission(
            user.id,
            permission,
        ):
            raise AuthorizationError()

        return user

    return dependency


def enforce_university_scope(
    db: Session,
    user: User,
    university_id: UUID,
) -> None:
    roles = RoleRepository(db).get_user_roles(user.id)

    if "super_admin" in roles:
        return

    if user.university_id != university_id:
        raise AuthorizationError("Cross-university access denied")
