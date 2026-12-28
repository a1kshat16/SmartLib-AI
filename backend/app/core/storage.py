from backend.app.core.config import settings
from backend.app.core.logging import logger

STORAGE_DIRECTORIES = [
    "documents/raw",
    "documents/processed",
    "extracted/text",
    "extracted/images",
    "extracted/tables",
    "thumbnails",
    "temporary",
    "exports",
    "backups",
]


def initialize_storage():

    for directory in STORAGE_DIRECTORIES:
        path = settings.STORAGE_DIR / directory

        path.mkdir(
            parents=True,
            exist_ok=True,
        )

    logger.info("All storage directories initialized")
