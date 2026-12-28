from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.circulation import enum_type
from backend.app.models.enums import NotificationType
from backend.app.models.mixins import TimestampMixin, UUIDMixin


class Notification(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "notifications"

    __table_args__ = (
        Index(
            "ix_notifications_user_unread",
            "user_id",
            "is_read",
            "created_at",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    notification_type: Mapped[NotificationType] = mapped_column(
        enum_type(NotificationType, "notification_type")
    )

    title: Mapped[str] = mapped_column(String(250))
    message: Mapped[str] = mapped_column(Text)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False)

    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )

    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    deduplication_key: Mapped[str | None] = mapped_column(String(250), unique=True)

    notification_metadata: Mapped[dict | None] = mapped_column(JSONB)
