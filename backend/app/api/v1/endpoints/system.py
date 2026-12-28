from datetime import UTC, datetime

from fastapi import APIRouter, Response

from backend.app.core.config import settings
from backend.app.core.redis_client import (
    check_redis_connection,
)
from backend.app.database.session import (
    check_database_connection,
)
from backend.app.schemas.system import (
    HealthResponse,
    ReadinessResponse,
    SystemInfoResponse,
)

router = APIRouter(
    prefix="/system",
    tags=["System Monitoring"],
)


@router.get(
    "/health",
    response_model=HealthResponse,
)
def health():

    return HealthResponse(
        status="healthy",
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
)
def readiness(response: Response):

    database_ok = check_database_connection()
    redis_ok = check_redis_connection()

    ready = database_ok and redis_ok

    if not ready:
        response.status_code = 503

    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        postgresql=("connected" if database_ok else "disconnected"),
        redis=("connected" if redis_ok else "disconnected"),
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/info",
    response_model=SystemInfoResponse,
)
def system_info():

    return SystemInfoResponse(
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        university=settings.UNIVERSITY_NAME,
        library_scope=settings.LIBRARY_SCOPE,
        ai_mode=settings.AI_MODE,
        rag_mode=settings.RAG_MODE,
        ai_provider=settings.AI_PROVIDER,
        cloud_processing_enabled=(settings.ALLOW_CLOUD_PROCESSING),
        embedding_dimension=(settings.EMBEDDING_DIMENSION),
        max_upload_size_mb=(settings.MAX_UPLOAD_SIZE_MB),
    )
