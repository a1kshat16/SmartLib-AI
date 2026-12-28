from fastapi import APIRouter, Request

from backend.app.api.v1.endpoints.email_auth import LoginChallenge, begin_login_otp
from backend.app.core.config import settings
from backend.app.core.dependencies import (
    CurrentUser,
    DatabaseSession,
)
from backend.app.core.rate_limiter import enforce_rate_limit
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    TokenResponse,
)
from backend.app.services.auth.auth_service import AuthService
from backend.app.services.auth.token_service import TokenService

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def client_ip(request: Request) -> str:
    if request.client is None:
        return "unknown"

    return request.client.host


@router.post(
    "/login",
    response_model=LoginResponse | LoginChallenge,
)
def login(
    payload: LoginRequest,
    request: Request,
    db: DatabaseSession,
):
    ip = client_ip(request)

    enforce_rate_limit(
        f"login:{ip}",
        limit=10,
        window_seconds=60,
    )

    if settings.SMTP_LOGIN_OTP:
        return begin_login_otp(
            payload.identifier, payload.password.get_secret_value(), db
        )

    return AuthService(db).login(
        identifier=payload.identifier,
        password=payload.password.get_secret_value(),
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
)
def refresh(
    payload: RefreshTokenRequest,
    request: Request,
    db: DatabaseSession,
):
    ip = client_ip(request)

    enforce_rate_limit(
        f"refresh:{ip}",
        limit=30,
        window_seconds=60,
    )

    return TokenService(db).rotate(
        refresh_token=payload.refresh_token.get_secret_value(),
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )


@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def get_me(
    user: CurrentUser,
    db: DatabaseSession,
):
    return AuthService(db).get_profile(user)


@router.post(
    "/logout",
    response_model=MessageResponse,
)
def logout(
    payload: LogoutRequest,
    user: CurrentUser,
    db: DatabaseSession,
):
    TokenService(db).logout(
        refresh_token=payload.refresh_token.get_secret_value(),
        user_id=user.id,
    )

    return MessageResponse(message="Logged out successfully")


@router.post(
    "/change-password",
    response_model=MessageResponse,
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: CurrentUser,
    db: DatabaseSession,
):
    enforce_rate_limit(
        f"password-change:{user.id}",
        limit=5,
        window_seconds=60,
    )

    AuthService(db).change_password(
        user=user,
        current_password=payload.current_password.get_secret_value(),
        new_password=payload.new_password.get_secret_value(),
    )

    return MessageResponse(message="Password changed successfully")
