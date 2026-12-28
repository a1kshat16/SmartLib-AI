"""Email-confirmed student registration. No role or university is accepted from the client."""

import json
import secrets
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.api.v1.endpoints.email_auth import Token, key
from backend.app.core.config import settings
from backend.app.core.dependencies import DatabaseSession
from backend.app.core.rate_limiter import enforce_rate_limit
from backend.app.core.redis_client import get_redis_client
from backend.app.core.security import hash_password
from backend.app.models import University, User
from backend.app.repositories.user_repository import UserRepository
from backend.app.services.auth.user_service import UserService
from backend.app.services.notifications.mailer import send_email

router = APIRouter(prefix="/auth", tags=["Registration"])
REGISTRATION_TTL = 30 * 60


class Register(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str = Field(min_length=2, max_length=200)
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: str = Field(min_length=5, max_length=254)
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        local, separator, domain = value.rpartition("@")
        if not separator or not local or "." not in domain or value.count("@") != 1 or any(c.isspace() for c in value):
            raise ValueError("Enter a valid email address")
        return value.lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value):
        return value.lower()


def registration_allowed(email: str):
    if not (settings.SELF_REGISTRATION_ENABLED and settings.SMTP_ENABLED and settings.SMTP_LOGIN_OTP):
        raise HTTPException(503, "Registration is unavailable. Contact the library administrator.")
    domain = settings.REGISTRATION_EMAIL_DOMAIN.strip().lower().lstrip("@")
    if domain and email.rpartition("@")[2].lower() != domain:
        raise HTTPException(403, "Use your institution's approved email address.")


def university_for_registration(db):
    # Use the pre-seeded administrator's active university; never trust a caller's affiliation.
    university_id = db.scalar(
        select(University.id)
        .join(User, User.university_id == University.id)
        .where(User.username == "smartlib_admin", User.deleted_at.is_(None),
               User.status == "active", University.is_active.is_(True))
    )
    if university_id is None:
        raise HTTPException(503, "The library has not been configured for registration.")
    return university_id


def ensure_available(db, username, email):
    repository = UserRepository(db)
    if repository.get_by_username(username) or repository.get_by_email(email):
        raise HTTPException(409, "Username or email is unavailable. Sign in or reset your password.")


@router.post("/register", status_code=202)
def register(payload: Register, request: Request, db: DatabaseSession):
    ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(f"register-ip:{ip}", 5, 600)
    enforce_rate_limit(f"register-email:{payload.email}", 3, 1800)
    registration_allowed(payload.email)
    university_for_registration(db)
    ensure_available(db, payload.username, payload.email)

    token = secrets.token_urlsafe(40)
    redis = get_redis_client()
    pending_key = key("registration", token)
    # Pending registration contains only an Argon2 hash, never the submitted plaintext password.
    redis.set(
        pending_key,
        json.dumps({
            "full_name": payload.full_name,
            "username": payload.username,
            "email": payload.email,
            "password_hash": hash_password(payload.password.get_secret_value()),
        }),
        ex=REGISTRATION_TTL,
    )
    url = settings.PUBLIC_APP_URL.rstrip("/") + "/verify-registration#token=" + quote(token, safe="")
    try:
        send_email(
            payload.email, "Confirm your student registration",
            "To create your SmartLib student account, confirm this registration within 30 minutes. "
            "If you did not request it, ignore this message. Sign-in always requires a fresh email code.",
            link=url,
        )
    except Exception as exc:
        redis.delete(pending_key)
        raise HTTPException(503, "Email could not be delivered. Try again later.") from exc
    return {"message": "Check your email for a registration link. Your account is created only after you confirm it."}


@router.post("/verify-registration", status_code=201)
def verify_registration(payload: Token, request: Request, db: DatabaseSession):
    ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(f"register-verify:{ip}", 10, 60)
    raw = get_redis_client().getdel(key("registration", payload.token))
    if not raw:
        raise HTTPException(400, "Invalid or expired registration link. Register again for a new link.")
    pending = json.loads(raw)
    registration_allowed(pending["email"])
    university_id = university_for_registration(db)
    ensure_available(db, pending["username"], pending["email"])
    service = UserService(db)
    try:
        user = service.users.create(
            full_name=pending["full_name"], username=pending["username"], email=pending["email"],
            password_hash=pending["password_hash"], university_id=university_id,
            status="active", is_verified=True,
        )
        service.assign_role(user.id, "student", None)
        service.audit.record(
            action="user.self_register", entity_type="user", entity_id=user.id,
            actor_id=user.id, university_id=university_id,
            new_values={"username": user.username, "role": "student"},
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Username or email is unavailable. Sign in or reset your password.") from exc
    return {"message": "Student account created and email verified. Sign in to receive your OTP."}
