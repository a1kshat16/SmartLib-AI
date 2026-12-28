from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base
from backend.app.models.mixins import (
    TimestampMixin,
    UUIDMixin,
)


class DocumentEmbedding(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "document_embeddings"

    __table_args__ = (
        UniqueConstraint(
            "chunk_id",
            "model_name",
            "model_version",
        ),
        CheckConstraint(
            "dimension = 384",
            name="valid_embedding_dimension",
        ),
        Index(
            "ix_document_embeddings_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={
                "m": 16,
                "ef_construction": 64,
            },
            postgresql_ops={
                "embedding": "vector_cosine_ops",
            },
        ),
    )

    chunk_id: Mapped[UUID] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    model_name: Mapped[str] = mapped_column(String(250), nullable=False)

    model_version: Mapped[str] = mapped_column(
        String(100), default="default", nullable=False
    )

    dimension: Mapped[int] = mapped_column(Integer, default=384, nullable=False)

    embedding: Mapped[list[float]] = mapped_column(Vector(384), nullable=False)
