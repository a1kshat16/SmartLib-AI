from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import (
    DocumentStatus,
    DocumentVisibility,
)
from backend.app.models.mixins import (
    SoftDeleteMixin,
    TimestampMixin,
    UUIDMixin,
)


class Document(
    UUIDMixin,
    TimestampMixin,
    SoftDeleteMixin,
    Base,
):
    __tablename__ = "documents"

    __table_args__ = (
        CheckConstraint(
            "file_size > 0",
            name="positive_file_size",
        ),
        CheckConstraint(
            "page_count >= 0",
            name="valid_page_count",
        ),
        CheckConstraint(
            "processing_progress BETWEEN 0 AND 100",
            name="valid_processing_progress",
        ),
        CheckConstraint(
            "visibility <> 'department' OR department_id IS NOT NULL",
            name="department_visibility_requires_department",
        ),
    )

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    book_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("books.id", ondelete="SET NULL"),
        index=True,
    )

    uploaded_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    department_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)

    description: Mapped[str | None] = mapped_column(Text)

    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)

    storage_path: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)

    mime_type: Mapped[str] = mapped_column(
        String(100),
        default="application/pdf",
        nullable=False,
    )

    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)

    checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    language: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)

    visibility: Mapped[DocumentVisibility] = mapped_column(
        Enum(
            DocumentVisibility,
            name="document_visibility",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=DocumentVisibility.PRIVATE,
        nullable=False,
        index=True,
    )

    status: Mapped[DocumentStatus] = mapped_column(
        Enum(
            DocumentStatus,
            name="document_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=DocumentStatus.UPLOADED,
        nullable=False,
        index=True,
    )

    processing_progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    processing_error: Mapped[str | None] = mapped_column(Text)

    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    has_images: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    has_tables: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    allow_cloud_processing: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    allow_download: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    thumbnail_path: Mapped[str | None] = mapped_column(String(1000))

    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def is_ready(self) -> bool:
        return self.status == DocumentStatus.COMPLETED and not self.is_deleted


class DocumentPermission(TimestampMixin, Base):
    __tablename__ = "document_permissions"

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )

    granted_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    can_read: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    can_download: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    can_use_ai: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Bookmark(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "bookmarks"

    __table_args__ = (
        CheckConstraint(
            "page_number > 0",
            name="positive_bookmark_page",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    page_number: Mapped[int] = mapped_column(Integer, nullable=False)

    title: Mapped[str | None] = mapped_column(String(250))
    notes: Mapped[str | None] = mapped_column(Text)


class ReadingHistory(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "reading_history"

    __table_args__ = (
        UniqueConstraint("user_id", "document_id"),
        CheckConstraint(
            "last_page > 0",
            name="positive_last_page",
        ),
        CheckConstraint(
            "progress_percent BETWEEN 0 AND 100",
            name="valid_reading_progress",
        ),
        CheckConstraint(
            "total_reading_seconds >= 0",
            name="valid_reading_time",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    last_page: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    total_reading_seconds: Mapped[int] = mapped_column(
        BigInteger, default=0, nullable=False
    )

    last_read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
