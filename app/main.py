"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.router import api_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Startup / shutdown hooks (DB pool is created lazily)."""
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=__version__,
    description=(
        "Vazifalar boshqaruvi uchun REST API: JWT autentifikatsiya, "
        "rolga asoslangan ruxsatlar (user/admin)."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.include_router(api_router)
