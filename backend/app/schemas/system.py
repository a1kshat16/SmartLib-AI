from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    application: str
    version: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    status: str
    postgresql: str
    redis: str
    timestamp: datetime


class SystemInfoResponse(BaseModel):
    application: str
    version: str

    university: str
    library_scope: str

    ai_mode: str
    rag_mode: str
    ai_provider: str

    cloud_processing_enabled: bool

    embedding_dimension: int
    max_upload_size_mb: int
