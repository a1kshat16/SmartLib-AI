from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "SmartLib AI"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # University
    UNIVERSITY_NAME: str = "Demo University"
    LIBRARY_SCOPE: str = "university"

    # API
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"

    # PostgreSQL
    DATABASE_URL: SecretStr

    # Redis
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    REDIS_QUEUE: str = "smartlib_jobs"

    # Security
    SECRET_KEY: SecretStr = Field(min_length=32)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Frontend
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # AI architecture
    AI_MODE: Literal["local", "cloud", "hybrid"] = "hybrid"

    RAG_MODE: Literal["text", "multimodal"] = "multimodal"

    AI_PROVIDER: Literal["ollama", "gemini"] = "ollama"

    # Ollama
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_TEXT_MODEL: str = "qwen2.5:3b"
    OLLAMA_VISION_MODEL: str = ""

    # Gemini
    GEMINI_API_KEY: SecretStr = SecretStr("")
    GEMINI_MODEL: str = ""
    ALLOW_CLOUD_PROCESSING: bool = False

    # Embeddings
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    EMBEDDING_DIMENSION: int = 384

    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # RAG configuration
    CHUNK_SIZE: int = 400
    CHUNK_OVERLAP: int = 60
    RETRIEVAL_TOP_K: int = 20
    RERANK_TOP_K: int = 5

    # Document configuration
    MAX_UPLOAD_SIZE_MB: int = 100

    # Library policies
    DEFAULT_LOAN_DAYS: int = 14
    MAX_BOOKS_PER_STUDENT: int = 5
    FINE_PER_DAY: Decimal = Decimal("2.00")

    # Full-stack deployment and notification worker
    PUBLIC_APP_URL: str = "http://127.0.0.1:8000"
    SMTP_ENABLED: bool = True
    SMTP_LOGIN_OTP: bool = True
    SELF_REGISTRATION_ENABLED: bool = True
    REGISTRATION_EMAIL_DOMAIN: str = ""
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: int = 1025
    SMTP_SECURITY: Literal["none", "starttls", "ssl"] = "none"
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: SecretStr = SecretStr("")
    SMTP_FROM: str = "SmartLib AI <library@smartlib.local>"
    SMTP_ALLOW_DEMO_RECIPIENTS: bool = True
    SMTP_MAX_ATTEMPTS: int = 5
    EMAIL_REMINDER_DAYS: int = 2
    AI_EMBED_MODEL: str = ""
    AI_TIMEOUT_SECONDS: int = 150
    AI_MAX_PDF_PAGES: int = 120
    AI_MAX_SCANNED_PAGES: int = 12
    TESSERACT_CMD: str = ""

    # Logging
    LOG_LEVEL: str = "INFO"

    # File storage
    STORAGE_DIR: Path = BASE_DIR / "storage"
    LOG_DIR: Path = BASE_DIR / "logs"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
