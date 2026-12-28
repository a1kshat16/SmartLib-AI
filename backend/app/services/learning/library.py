import hashlib
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import and_, func, literal_column, or_, select
from sqlalchemy.orm import Session

from backend.app.core.authorization import AuthorizationService
from backend.app.core.config import settings
from backend.app.models import Document, DocumentChunk, DocumentEmbedding, DocumentPage
from backend.app.services.learning.processing import chunks
from backend.app.services.learning.provider import embeddings


def access_filter(actor):
    """Private documents never become visible to administrators by role alone."""
    return and_(
        Document.university_id == actor.university_id,
        Document.deleted_at.is_(None),
        or_(
            Document.uploaded_by == actor.id,
            Document.visibility == "university",
            and_(
                Document.visibility == "department",
                actor.department_id is not None,
                Document.department_id == actor.department_id,
            ),
        ),
    )


def require_document(db, actor, doc_id: UUID):
    AuthorizationService(db).require_permission(actor, "document.read")
    doc = db.scalar(select(Document).where(Document.id == doc_id, access_filter(actor)))
    if doc is None:
        raise HTTPException(404, "Document not found.")
    return doc


def document_dict(doc):
    return {
        "id": doc.id,
        "title": doc.title,
        "filename": doc.original_filename,
        "pages": doc.page_count,
        "status": doc.status,
        "visibility": doc.visibility,
        "mime_type": doc.mime_type,
        "created_at": doc.created_at,
        "can_cloud": doc.allow_cloud_processing,
        "allow_download": doc.allow_download,
    }


def store_document(
    db: Session,
    actor,
    title,
    filename,
    payload,
    pages,
    *,
    photo=False,
    visibility="private",
    cloud=False,
    analysis=None,
):
    auth = AuthorizationService(db)
    auth.require_permission(actor, "document.upload")
    if actor.university_id is None:
        raise HTTPException(400, "University affiliation is required.")
    if visibility != "private":
        auth.require_permission(actor, "document.manage")
    if visibility == "department" and not actor.department_id:
        raise HTTPException(400, "Department affiliation required.")
    if visibility not in {"private", "department", "university"}:
        raise HTTPException(400, "Invalid document visibility.")
    if cloud and not settings.ALLOW_CLOUD_PROCESSING:
        raise HTTPException(403, "Cloud processing is disabled.")
    doc_id = uuid4()
    relative = Path("documents/raw") / f"{doc_id}{'.jpg' if photo else '.pdf'}"
    path = settings.STORAGE_DIR / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    try:
        doc = Document(
            id=doc_id,
            university_id=actor.university_id,
            uploaded_by=actor.id,
            department_id=actor.department_id,
            title=title[:500],
            original_filename=Path(filename).name[:500],
            storage_path=relative.as_posix(),
            mime_type="image/jpeg" if photo else "application/pdf",
            file_size=len(payload),
            checksum=hashlib.sha256(payload).hexdigest(),
            page_count=len(pages),
            visibility=visibility,
            status="completed",
            processing_progress=100,
            processed_at=datetime.now(UTC),
            allow_download=True,
            allow_cloud_processing=cloud,
            is_scanned=photo or any(p["ocr"] for p in pages),
        )
        db.add(doc)
        db.flush()
        all_chunks = []
        for page in pages:
            row = DocumentPage(
                document_id=doc_id,
                page_number=page["number"],
                extracted_text=page["text"],
                word_count=len(page["text"].split()),
                is_ocr_required=page["ocr"],
                extraction_metadata=analysis if photo else None,
            )
            db.add(row)
            db.flush()
            for content, count, digest in chunks(page["text"]):
                chunk = DocumentChunk(
                    document_id=doc_id,
                    page_id=row.id,
                    chunk_index=len(all_chunks),
                    content=content,
                    token_count=count,
                    content_hash=digest,
                    page_start=page["number"],
                    page_end=page["number"],
                    chunk_type="ocr" if page["ocr"] else "text",
                )
                db.add(chunk)
                all_chunks.append(chunk)
        db.flush()
        # Optional local embeddings; no remote embedding calls for private documents.
        for start in range(0, len(all_chunks), 32):
            batch = all_chunks[start : start + 32]
            vectors = embeddings([item.content for item in batch])
            if vectors is None:
                break
            for item, vector in zip(batch, vectors, strict=True):
                db.add(
                    DocumentEmbedding(
                        chunk_id=item.id,
                        model_name=settings.AI_EMBED_MODEL,
                        model_version="default",
                        dimension=384,
                        embedding=vector,
                    )
                )
        db.commit()
        return document_dict(doc)
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise


def retrieve(db, doc, question, page=None):
    conditions = [DocumentChunk.document_id == doc.id]
    if page is not None:
        conditions.append(DocumentChunk.page_start == page)
    lookup = func.websearch_to_tsquery(literal_column("'simple'::regconfig"), question)
    rank = func.ts_rank_cd(DocumentChunk.search_vector, lookup)
    lexical = db.scalars(
        select(DocumentChunk)
        .where(*conditions)
        .order_by(rank.desc(), DocumentChunk.chunk_index)
        .limit(7)
    ).all()
    semantic = []
    query_vectors = embeddings([question])
    if query_vectors:
        semantic = db.scalars(
            select(DocumentChunk)
            .join(DocumentEmbedding, DocumentEmbedding.chunk_id == DocumentChunk.id)
            .where(*conditions, DocumentEmbedding.model_name == settings.AI_EMBED_MODEL)
            .order_by(DocumentEmbedding.embedding.cosine_distance(query_vectors[0]))
            .limit(6)
        ).all()
    merged = {}
    for i in range(max(len(lexical), len(semantic))):
        for source in (semantic, lexical):
            if i < len(source):
                merged.setdefault(source[i].id, source[i])
    return list(merged.values())[:8]
