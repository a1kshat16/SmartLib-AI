from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.v1.router import api_router
from backend.app.core.config import BASE_DIR, settings
from backend.app.core.logging import logger
from backend.app.core.redis_client import get_redis_client
from backend.app.core.storage import initialize_storage
from backend.app.database.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info(
        "Starting %s version %s",
        settings.APP_NAME,
        settings.APP_VERSION,
    )

    initialize_storage()

    logger.info("Application initialization completed")

    try:
        yield

    finally:
        engine.dispose()

        get_redis_client().close()
        get_redis_client.cache_clear()

        logger.info("SmartLib AI stopped")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Advanced University Library Management and Multimodal AI Book Assistant"
    ),
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url=("/openapi.json" if settings.DEBUG else None),
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)


app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)


FRONTEND = BASE_DIR / "frontend" / "dist"
if (FRONTEND / "assets").is_dir():
    app.mount(
        "/assets", StaticFiles(directory=FRONTEND / "assets"), name="frontend_assets"
    )


@app.get("/", tags=["Application"])
def root(request: Request):
    if (
        "text/html" in request.headers.get("accept", "")
        and (FRONTEND / "index.html").is_file()
    ):
        return FileResponse(
            FRONTEND / "index.html", headers={"Cache-Control": "no-store"}
        )
    return {
        "message": "Welcome to SmartLib AI",
        "version": settings.APP_VERSION,
        "status": "running",
        "documentation": ("/docs" if settings.DEBUG else None),
    }


@app.get("/{page_path:path}", include_in_schema=False)
def frontend_route(page_path: str):
    section = page_path.split("/", 1)[0]
    if section in {
        "admin",
        "login",
        "register",
        "verify-registration",
        "user",
        "forgot-password",
        "reset-password",
        "verify-email",
    }:
        if (FRONTEND / "index.html").is_file():
            return FileResponse(
                FRONTEND / "index.html", headers={"Cache-Control": "no-store"}
            )
    if (
        page_path in {"favicon.svg", "manifest.webmanifest"}
        and (FRONTEND / page_path).is_file()
    ):
        return FileResponse(FRONTEND / page_path)
    raise HTTPException(404, "Not found")
