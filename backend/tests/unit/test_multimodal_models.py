import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from backend.app.database.base import Base
from backend.app.models.digital_library import Document
from backend.app.models.document import DocumentChunk
from backend.app.models.embedding import DocumentEmbedding
from backend.app.models.enums import (
    ChunkType,
    DocumentStatus,
    DocumentVisibility,
    JobStatus,
)
from backend.app.models.processing_job import DocumentProcessingJob


def test_digital_library_tables():
    expected = {
        "documents",
        "document_permissions",
        "bookmarks",
        "reading_history",
    }

    assert expected <= set(Base.metadata.tables)


def test_multimodal_tables():
    expected = {
        "document_pages",
        "document_images",
        "document_tables",
        "document_chunks",
        "document_embeddings",
        "document_processing_jobs",
    }

    assert expected <= set(Base.metadata.tables)


@pytest.mark.parametrize("status", list(DocumentStatus))
def test_document_readiness(status):
    document = Document(
        title="Artificial Intelligence",
        status=status,
    )

    assert document.is_ready == (status == DocumentStatus.COMPLETED)


def test_embedding_dimension():
    column = DocumentEmbedding.__table__.c.embedding

    assert column.type.dim == 384


def test_hnsw_index():
    index = next(
        item
        for item in DocumentEmbedding.__table__.indexes
        if item.name == "ix_document_embeddings_hnsw"
    )

    ddl = str(CreateIndex(index).compile(dialect=postgresql.dialect()))

    assert "hnsw" in ddl.lower()
    assert "vector_cosine_ops" in ddl


def test_gin_index():
    index = next(
        item
        for item in DocumentChunk.__table__.indexes
        if item.name == "ix_document_chunks_search_vector"
    )

    ddl = str(CreateIndex(index).compile(dialect=postgresql.dialect()))

    assert "gin" in ddl.lower()


def test_generated_search_vector():
    column = DocumentChunk.__table__.c.search_vector

    assert column.computed is not None
    assert column.computed.persisted


def test_document_visibility():
    assert DocumentVisibility.PRIVATE.value == "private"
    assert DocumentVisibility.DEPARTMENT.value == "department"
    assert DocumentVisibility.UNIVERSITY.value == "university"


@pytest.mark.parametrize("chunk_type", list(ChunkType))
def test_multimodal_chunk_types(chunk_type):
    chunk = DocumentChunk(
        chunk_type=chunk_type,
        content="Sample extracted content",
        page_start=1,
        page_end=1,
    )

    assert chunk.chunk_type == chunk_type


def test_processing_job_status():
    assert JobStatus.PENDING.value == "pending"
    assert JobStatus.RUNNING.value == "running"
    assert JobStatus.COMPLETED.value == "completed"
    assert JobStatus.FAILED.value == "failed"


def test_cloud_processing_disabled_by_default():
    column = Document.__table__.c.allow_cloud_processing

    assert column.default.arg is False


def test_private_document_by_default():
    column = Document.__table__.c.visibility

    assert column.default.arg == DocumentVisibility.PRIVATE


def test_processing_job_queue_id_unique():
    column = DocumentProcessingJob.__table__.c.queue_job_id

    assert column.unique


def test_multimodal_schema_compilation():
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))

        assert "CREATE TABLE" in ddl
