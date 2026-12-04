"""HTTP layer: routers and endpoints."""

from app.api import health
from app.api.v1.router import api_v1_router
from fastapi import APIRouter

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(api_v1_router, prefix="/api/v1")
