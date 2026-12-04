"""User endpoints (only `/me` so far; admin CRUD comes later)."""

from fastapi import APIRouter, Depends

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.user import UserRead

router = APIRouter()


@router.get(
    "/me",
    response_model=UserRead,
    summary="Joriy foydalanuvchi",
    responses={401: {"description": "Token yaroqsiz yoki yo'q"}},
)
async def read_me(user: User = Depends(get_current_user)) -> User:
    return user
