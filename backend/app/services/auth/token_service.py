import hashlib
from datetime import UTC, datetime
from uuid import UUID

import jwt
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.exceptions import AuthenticationError
from backend.app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from backend.app.repositories.token_repository import TokenRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import TokenResponse


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenService:
    def __init__(self, db: Session):
        self.db = db
        self.tokens = TokenRepository(db)
        self.users = UserRepository(db)

    def issue_tokens(
        self,
        user_id: UUID,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenResponse:
        access_token = create_access_token(str(user_id))
        refresh_token = create_refresh_token(str(user_id))

        payload = decode_token(
            refresh_token,
            expected_type="refresh",
        )

        expires_at = datetime.fromtimestamp(
            payload["exp"],
            tz=UTC,
        )

        self.tokens.create(
            user_id=user_id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60),
        )

    def rotate(
        self,
        refresh_token: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenResponse:
        try:
            payload = decode_token(
                refresh_token,
                expected_type="refresh",
            )
            user_id = UUID(payload["sub"])

        except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
            raise AuthenticationError("Invalid refresh token") from exc

        stored = self.tokens.get_by_hash(
            hash_token(refresh_token),
            lock=True,
        )

        if (
            stored is None
            or stored.user_id != user_id
            or stored.revoked_at is not None
            or stored.expires_at <= datetime.now(UTC)
        ):
            raise AuthenticationError("Refresh token expired or revoked")

        user = self.users.get_by_id(user_id)

        if user is None or not user.is_active:
            raise AuthenticationError("Account unavailable")

        self.tokens.revoke(stored)

        response = self.issue_tokens(
            user_id,
            ip_address,
            user_agent,
        )

        self.db.commit()

        return response

    def logout(
        self,
        refresh_token: str,
        user_id: UUID,
    ) -> None:
        stored = self.tokens.get_by_hash(
            hash_token(refresh_token),
            lock=True,
        )

        if (
            stored is not None
            and stored.user_id == user_id
            and stored.revoked_at is None
        ):
            self.tokens.revoke(stored)

        self.db.commit()
