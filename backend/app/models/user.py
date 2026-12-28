from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import UserStatus
from backend.app.models.mixins import (
    SoftDeleteMixin,
    TimestampMixin,
    UUIDMixin,
)


class User(
    UUIDMixin,
    TimestampMixin,
    SoftDeleteMixin,
    Base,
):
    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint(
            "university_id",
            "registration_number",
        ),
        CheckConstraint(
            "semester IS NULL OR semester BETWEEN 1 AND 12",
            name="valid_semester",
        ),
    )

    university_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "universities.id",
            ondelete="RESTRICT",
        ),
        index=True,
    )

    college_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "colleges.id",
            ondelete="RESTRICT",
        ),
        index=True,
    )

    department_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "departments.id",
            ondelete="RESTRICT",
        ),
        index=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        CITEXT(),
        unique=True,
        nullable=False,
    )

    username: Mapped[str] = mapped_column(
        CITEXT(),
        unique=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
    )

    registration_number: Mapped[str | None] = mapped_column(
        String(50),
    )

    semester: Mapped[int | None] = mapped_column(
        Integer,
    )

    profile_image: Mapped[str | None] = mapped_column(
        String(500),
    )

    status: Mapped[UserStatus] = mapped_column(
        Enum(
            UserStatus,
            name="user_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=UserStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    last_login: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    @property
    def is_active(self) -> bool:
        return self.status == UserStatus.ACTIVE and not self.is_deleted


class RefreshToken(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    ip_address: Mapped[str | None] = mapped_column(
        String(45),
    )

    user_agent: Mapped[str | None] = mapped_column(
        String(500),
    )

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None
