from sqlalchemy.orm import Session

from backend.app.core.exceptions import AuthenticationError
from backend.app.core.security import (
    hash_password,
    verify_password,
)
from backend.app.models.user import User
from backend.app.repositories.role_repository import RoleRepository
from backend.app.repositories.token_repository import TokenRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import (
    CurrentUserResponse,
    LoginResponse,
)
from backend.app.services.auth.token_service import TokenService

DUMMY_PASSWORD_HASH = hash_password("SmartLib-Dummy-Password-Not-An-Account")


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)
        self.tokens = TokenService(db)

    def get_profile(self, user: User) -> CurrentUserResponse:
        return CurrentUserResponse(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            username=user.username,
            university_id=user.university_id,
            college_id=user.college_id,
            department_id=user.department_id,
            status=user.status,
            is_verified=user.is_verified,
            roles=self.roles.get_user_roles(user.id),
            permissions=self.roles.get_user_permissions(user.id),
        )

    def login(
        self,
        identifier: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> LoginResponse:
        user = self.users.get_by_identifier(identifier)

        stored_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH

        valid = verify_password(
            password,
            stored_hash,
        )

        if user is None or not valid or not user.is_active:
            raise AuthenticationError("Invalid username or password")

        self.users.update_last_login(user)

        tokens = self.tokens.issue_tokens(
            user.id,
            ip_address,
            user_agent,
        )

        response = LoginResponse(
            **tokens.model_dump(),
            user=self.get_profile(user),
        )

        self.db.commit()

        return response

    def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
    ) -> None:
        if not verify_password(
            current_password,
            user.password_hash,
        ):
            raise AuthenticationError("Current password is incorrect")

        self.users.update_password(
            user,
            hash_password(new_password),
        )

        TokenRepository(self.db).revoke_all(user.id)

        self.db.commit()
