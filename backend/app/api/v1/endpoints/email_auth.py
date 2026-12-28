"""Rate-limited, expiring, one-time email reset and verification links."""

import hashlib
import hmac
import json
import secrets
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.dependencies import CurrentUser, DatabaseSession
from backend.app.core.exceptions import AuthenticationError
from backend.app.core.logging import logger
from backend.app.core.rate_limiter import enforce_rate_limit
from backend.app.core.redis_client import get_redis_client
from backend.app.core.security import hash_password, verify_password
from backend.app.models import User
from backend.app.repositories.token_repository import TokenRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import LoginResponse
from backend.app.services.auth.auth_service import DUMMY_PASSWORD_HASH, AuthService
from backend.app.services.notifications.mailer import send_email

router = APIRouter(prefix="/auth", tags=["Email Account Security"])


class Forgot(BaseModel):
    identifier: str = Field(min_length=1, max_length=254)


class Token(BaseModel):
    token: str = Field(min_length=30, max_length=256)


class Reset(Token):
    new_password: SecretStr = Field(min_length=12, max_length=128)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def key(purpose, token):
    return f"smartlib:email:{purpose}:{digest(token)}"


def issue_link(user, purpose, ttl):
    token = secrets.token_urlsafe(40)
    store = get_redis_client()
    record = {
        "user_id": str(user.id),
        "email": user.email,
        "password_fingerprint": digest(user.password_hash),
    }
    store.set(key(purpose, token), json.dumps(record), ex=ttl)
    route = "reset-password" if purpose == "reset" else "verify-email"
    url = (
        settings.PUBLIC_APP_URL.rstrip("/")
        + "/"
        + route
        + "#token="
        + quote(token, safe="")
    )
    try:
        send_email(
            user.email,
            "Password reset" if purpose == "reset" else "Verify your email",
            f"Hello {user.full_name},\nThis single-use link expires in {ttl // 60} minutes. "
            "Ignore this message if you did not request it.",
            link=url,
        )
    except Exception:
        store.delete(key(purpose, token))
        raise


def consume(db, purpose, token):
    raw = get_redis_client().getdel(key(purpose, token))
    if not raw:
        raise HTTPException(400, "Invalid or expired link.")
    data = json.loads(raw)
    user = db.scalar(
        select(User).where(User.id == UUID(data["user_id"])).with_for_update()
    )
    if (
        not user
        or not user.is_active
        or user.email != data["email"]
        or digest(user.password_hash) != data["password_fingerprint"]
    ):
        raise HTTPException(400, "Invalid or expired link.")
    return user


@router.post("/forgot-password")
def forgot(payload: Forgot, request: Request, db: DatabaseSession):
    ip = request.client.host if request.client else "unknown"
    enforce_rate_limit("forgot-ip:" + ip, 5, 60)
    enforce_rate_limit(
        "forgot-identifier:" + payload.identifier.lower().strip(), 3, 600
    )
    user = UserRepository(db).get_by_identifier(payload.identifier)
    if (
        user is not None
        and user.is_active
        and user.is_verified
        and settings.SMTP_ENABLED
    ):
        try:
            issue_link(user, "reset", 15 * 60)
        except Exception:
            logger.warning("Password reset email delivery failed")
    return {"message": "If a verified account exists, a reset link will be sent."}


@router.post("/reset-password")
def reset(payload: Reset, request: Request, db: DatabaseSession):
    enforce_rate_limit(
        "reset:" + (request.client.host if request.client else "unknown"), 10, 60
    )
    user = consume(db, "reset", payload.token)
    user.password_hash = hash_password(payload.new_password.get_secret_value())
    TokenRepository(db).revoke_all(user.id)
    db.commit()
    return {"message": "Password changed. Sign in again."}


@router.post("/send-verification")
def send_verification(actor: CurrentUser, db: DatabaseSession):
    enforce_rate_limit(f"verify:{actor.id}", 3, 600)
    if actor.is_verified:
        return {"message": "Email is already verified."}
    try:
        issue_link(actor, "verify", 30 * 60)
    except Exception as exc:
        raise HTTPException(
            503, "Email unavailable. Contact your administrator."
        ) from exc
    return {"message": "Verification email sent."}


@router.post("/verify-email")
def verify(payload: Token, request: Request, db: DatabaseSession):
    enforce_rate_limit(
        "verify-token:" + (request.client.host if request.client else "unknown"), 10, 60
    )
    user = consume(db, "verify", payload.token)
    user.is_verified = True
    db.commit()
    return {"message": "Email verified."}


class LoginChallenge(BaseModel):
    otp_required: bool = True
    challenge_id: str
    expires_in: int = 300


class VerifyLoginOTP(BaseModel):
    challenge_id: str = Field(min_length=30, max_length=128)
    code: str = Field(pattern=r"^[0-9]{6}$")


def begin_login_otp(identifier, password, db):
    user = UserRepository(db).get_by_identifier(identifier)
    stored = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    if not verify_password(password, stored) or user is None or not user.is_active:
        raise AuthenticationError("Invalid username or password")
    enforce_rate_limit(f"otp-send:{user.id}", 3, 300)
    if not user.is_verified:
        try:
            issue_link(user, "verify", 30 * 60)
        except Exception as exc:
            raise HTTPException(
                503, "Verification email unavailable. Contact your administrator."
            ) from exc
        raise HTTPException(
            403, "Verify your email using the link just sent, then sign in again."
        )
    challenge = secrets.token_urlsafe(32)
    code = f"{secrets.randbelow(1_000_000):06d}"
    secret = settings.SECRET_KEY.get_secret_value().encode()
    fingerprint = hmac.new(
        secret, (challenge + code).encode(), hashlib.sha256
    ).hexdigest()
    redis = get_redis_client()
    redis_key = key("login-otp", challenge)
    redis.set(
        redis_key,
        json.dumps(
            {
                "user_id": str(user.id),
                "code_hash": fingerprint,
                "password_fingerprint": digest(user.password_hash),
                "email": user.email,
            }
        ),
        ex=300,
    )
    try:
        send_email(
            user.email,
            "Sign-in verification code",
            f"Your SmartLib sign-in code is {code}. It expires in five minutes. Do not share it.",
        )
    except Exception as exc:
        redis.delete(redis_key)
        raise HTTPException(
            503, "Cannot send verification code. Contact your administrator."
        ) from exc
    return LoginChallenge(challenge_id=challenge)


@router.post("/login-otp", response_model=LoginResponse)
def verify_login_otp(payload: VerifyLoginOTP, request: Request, db: DatabaseSession):
    if not settings.SMTP_LOGIN_OTP:
        raise HTTPException(400, "Email OTP login is not enabled.")
    enforce_rate_limit("otp-attempt:" + payload.challenge_id, 5, 300)
    enforce_rate_limit(
        "otp-ip:" + (request.client.host if request.client else "unknown"), 20, 60
    )
    redis = get_redis_client()
    redis_key = key("login-otp", payload.challenge_id)
    raw = redis.get(redis_key)
    if not raw:
        raise HTTPException(400, "Invalid or expired challenge.")
    record = json.loads(raw)
    secret = settings.SECRET_KEY.get_secret_value().encode()
    fingerprint = hmac.new(
        secret, (payload.challenge_id + payload.code).encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(fingerprint, record["code_hash"]):
        raise HTTPException(400, "Incorrect verification code.")
    if redis.getdel(redis_key) != raw:
        raise HTTPException(400, "Challenge already used.")
    user = db.scalar(
        select(User).where(User.id == UUID(record["user_id"])).with_for_update()
    )
    if (
        user is None
        or not user.is_active
        or not user.is_verified
        or user.email != record["email"]
        or digest(user.password_hash) != record["password_fingerprint"]
    ):
        raise HTTPException(400, "Account changed. Sign in again.")
    service = AuthService(db)
    service.users.update_last_login(user)
    token_response = service.tokens.issue_tokens(
        user.id,
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
    )
    result = LoginResponse(
        **token_response.model_dump(), user=service.get_profile(user)
    )
    db.commit()
    return result
