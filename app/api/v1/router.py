"""API v1 aggregation."""

from fastapi import APIRouter

from app.api.v1 import auth, tasks, users

api_v1_router = APIRouter()

api_v1_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_v1_router.include_router(users.router, prefix="/users", tags=["users"])
api_v1_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
