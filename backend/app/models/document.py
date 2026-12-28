from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.enums import ChunkType
from backend.app.models.mixins import (
    TimestampMixin,
    UUIDMixin,
)


class DocumentPage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_pages"

    __table_args__ = (
        UniqueConstraint("document_id", "page_number"),
        CheckConstraint(
            "page_number > 0",
            name="positive_page_number",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    page_number: Mapped[int] = mapped_column(Integer, nullable=False)

    extracted_text: Mapped[str | None] = mapped_column(Text)
    ocr_text: Mapped[str | None] = mapped_column(Text)

    chapter_title: Mapped[str | None] = mapped_column(String(500))

    page_image_path: Mapped[str | None] = mapped_column(String(1000))

    width: Mapped[float | None]
    height: Mapped[float | None]

    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_ocr_required: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    extraction_metadata: Mapped[dict | None] = mapped_column(JSONB)


class DocumentImage(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_images"

    __table_args__ = (
        UniqueConstraint("page_id", "image_index"),
        CheckConstraint(
            "image_index >= 0",
            name="valid_image_index",
        ),
    )

    page_id: Mapped[UUID] = mapped_column(
        ForeignKey("document_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    image_index: Mapped[int] = mapped_column(Integer, nullable=False)

    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)

    image_type: Mapped[str] = mapped_column(
        String(50), default="unknown", nullable=False
    )

    mime_type: Mapped[str | None] = mapped_column(String(100))

    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)

    bounding_box: Mapped[list | None] = mapped_column(JSONB)

    caption: Mapped[str | None] = mapped_column(Text)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    ai_description: Mapped[str | None] = mapped_column(Text)

    vision_model: Mapped[str | None] = mapped_column(String(250))

    image_metadata: Mapped[dict | None] = mapped_column(JSONB)


class DocumentTable(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_tables"

    __table_args__ = (
        UniqueConstraint("page_id", "table_index"),
        CheckConstraint(
            "table_index >= 0",
            name="valid_table_index",
        ),
    )

    page_id: Mapped[UUID] = mapped_column(
        ForeignKey("document_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    table_index: Mapped[int] = mapped_column(Integer, nullable=False)

    caption: Mapped[str | None] = mapped_column(Text)

    row_count: Mapped[int | None] = mapped_column(Integer)
    column_count: Mapped[int | None] = mapped_column(Integer)

    headers: Mapped[list | None] = mapped_column(JSONB)

    table_data: Mapped[list] = mapped_column(JSONB, nullable=False)

    markdown_content: Mapped[str | None] = mapped_column(Text)

    bounding_box: Mapped[list | None] = mapped_column(JSONB)

    ai_description: Mapped[str | None] = mapped_column(Text)


class DocumentChunk(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_chunks"

    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index"),
        CheckConstraint(
            "chunk_index >= 0",
            name="valid_chunk_index",
        ),
        CheckConstraint(
            "page_start > 0 AND page_end >= page_start",
            name="valid_chunk_page_range",
        ),
        CheckConstraint(
            "token_count >= 0",
            name="valid_token_count",
        ),
        Index(
            "ix_document_chunks_search_vector",
            "search_vector",
            postgresql_using="gin",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    page_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("document_pages.id", ondelete="CASCADE"),
        index=True,
    )

    image_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("document_images.id", ondelete="CASCADE")
    )

    table_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("document_tables.id", ondelete="CASCADE")
    )

    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)

    chunk_type: Mapped[ChunkType] = mapped_column(
        Enum(
            ChunkType,
            name="document_chunk_type",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=ChunkType.TEXT,
        nullable=False,
        index=True,
    )

    content: Mapped[str] = mapped_column(Text, nullable=False)

    page_start: Mapped[int] = mapped_column(Integer, nullable=False)

    page_end: Mapped[int] = mapped_column(Integer, nullable=False)

    chapter_title: Mapped[str | None] = mapped_column(String(500))

    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    chunk_metadata: Mapped[dict | None] = mapped_column(JSONB)

    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple'::regconfig, content)",
            persisted=True,
        ),
    )
