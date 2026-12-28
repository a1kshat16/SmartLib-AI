from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import JobStatus
from backend.app.models.mixins import (
    TimestampMixin,
    UUIDMixin,
)


class DocumentProcessingJob(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_processing_jobs"

    __table_args__ = (
        CheckConstraint(
            "progress BETWEEN 0 AND 100",
            name="valid_job_progress",
        ),
        CheckConstraint(
            "attempt_count >= 0 AND max_attempts > 0",
            name="valid_job_attempts",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    requested_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    queue_job_id: Mapped[str | None] = mapped_column(String(250), unique=True)

    job_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    status: Mapped[JobStatus] = mapped_column(
        Enum(
            JobStatus,
            name="processing_job_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=JobStatus.PENDING,
        nullable=False,
        index=True,
    )

    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    current_stage: Mapped[str | None] = mapped_column(String(100))

    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    error_message: Mapped[str | None] = mapped_column(Text)

    job_parameters: Mapped[dict | None] = mapped_column(JSONB)

    result_metadata: Mapped[dict | None] = mapped_column(JSONB)
