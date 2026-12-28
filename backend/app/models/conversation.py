from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.circulation import enum_type
from backend.app.models.enums import AIProvider, MessageRole
from backend.app.models.mixins import (
    SoftDeleteMixin,
    TimestampMixin,
    UUIDMixin,
)


class ChatSession(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "chat_sessions"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    university_id: Mapped[UUID] = mapped_column(
        ForeignKey("universities.id", ondelete="RESTRICT"),
        index=True,
    )

    title: Mapped[str] = mapped_column(String(250), default="New Conversation")

    language: Mapped[str] = mapped_column(String(30), default="en")

    preferred_provider: Mapped[AIProvider | None] = mapped_column(
        enum_type(AIProvider, "chat_preferred_provider")
    )

    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)

    allow_cloud_processing: Mapped[bool] = mapped_column(Boolean, default=False)

    session_metadata: Mapped[dict | None] = mapped_column(JSONB)


class ChatSessionDocument(TimestampMixin, Base):
    __tablename__ = "chat_session_documents"

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        primary_key=True,
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )


class ChatMessage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "chat_messages"

    __table_args__ = (
        UniqueConstraint("session_id", "sequence_number"),
        CheckConstraint(
            "sequence_number >= 0",
            name="valid_message_sequence",
        ),
        CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0",
            name="valid_token_usage",
        ),
        CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="valid_latency",
        ),
    )

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        index=True,
    )

    sequence_number: Mapped[int] = mapped_column(Integer)

    role: Mapped[MessageRole] = mapped_column(
        enum_type(MessageRole, "chat_message_role")
    )

    content: Mapped[str] = mapped_column(Text)

    provider: Mapped[AIProvider | None] = mapped_column(
        enum_type(AIProvider, "chat_message_provider")
    )

    model_name: Mapped[str | None] = mapped_column(String(250))

    input_tokens: Mapped[int] = mapped_column(Integer, default=0)

    output_tokens: Mapped[int] = mapped_column(Integer, default=0)

    latency_ms: Mapped[int | None] = mapped_column(Integer)

    is_grounded: Mapped[bool | None] = mapped_column(Boolean)

    retrieval_metadata: Mapped[dict | None] = mapped_column(JSONB)


class MessageCitation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "message_citations"

    __table_args__ = (
        UniqueConstraint("message_id", "citation_number"),
        CheckConstraint(
            "citation_number > 0",
            name="positive_citation_number",
        ),
        CheckConstraint(
            "page_start > 0 AND page_end >= page_start",
            name="valid_citation_page_range",
        ),
    )

    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"),
        index=True,
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT"),
        index=True,
    )

    chunk_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="SET NULL")
    )

    citation_number: Mapped[int] = mapped_column(Integer)

    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)

    source_excerpt: Mapped[str | None] = mapped_column(Text)

    retrieval_score: Mapped[float | None]
    reranker_score: Mapped[float | None]


class AIFeedback(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "ai_feedback"

    __table_args__ = (
        UniqueConstraint("message_id", "user_id"),
        CheckConstraint(
            "rating BETWEEN 1 AND 5",
            name="valid_feedback_rating",
        ),
    )

    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"),
        index=True,
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )

    rating: Mapped[int] = mapped_column(Integer)

    is_helpful: Mapped[bool | None] = mapped_column(Boolean)

    is_factually_correct: Mapped[bool | None] = mapped_column(Boolean)

    comment: Mapped[str | None] = mapped_column(Text)
