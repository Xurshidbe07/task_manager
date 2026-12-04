"""User endpoints: own profile and admin management."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.schemas.user import UserList, UserRead, UserRoleUpdate, UserStatusUpdate

router = APIRouter()

admin_only = require_role(Role.ADMIN)

_NOT_FOUND = "Foydalanuvchi topilmadi"
_SELF = "O'zingizni o'zgartira olmaysiz"


async def _get_user_or_404(user_id: int, db: AsyncSession) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _NOT_FOUND)
    return user


@router.get(
    "/me",
    response_model=UserRead,
    summary="Joriy foydalanuvchi",
    responses={401: {"description": "Token yaroqsiz yoki yo'q"}},
)
async def read_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get(
    "",
    response_model=UserList,
    summary="Foydalanuvchilar ro'yxati (admin)",
    description="`search` username va email bo'yicha qidiradi.",
    responses={403: {"description": "Faqat admin uchun"}},
)
async def list_users(
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> UserList:
    stmt = select(User)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.username.ilike(pattern), User.email.ilike(pattern)))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (await db.scalars(stmt.order_by(User.id.desc()).limit(limit).offset(offset))).all()

    return UserList(items=list(rows), total=total, limit=limit, offset=offset)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Bitta foydalanuvchi (admin)",
    responses={403: {"description": "Faqat admin uchun"}, 404: {"description": _NOT_FOUND}},
)
async def get_user(
    user_id: int,
    _: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await _get_user_or_404(user_id, db)


@router.patch(
    "/{user_id}/role",
    response_model=UserRead,
    summary="Rolni o'zgartirish (admin)",
    responses={
        400: {"description": "O'z rolini o'zgartirish mumkin emas"},
        403: {"description": "Faqat admin uchun"},
        404: {"description": _NOT_FOUND},
    },
)
async def update_role(
    user_id: int,
    data: UserRoleUpdate,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> User:
    if user_id == admin.id:
        # Aks holda admin o'zini user qilib, tizimni "adminsiz" qoldirishi mumkin.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _SELF)

    user = await _get_user_or_404(user_id, db)
    user.role = data.role
    await db.commit()
    await db.refresh(user)
    return user


@router.patch(
    "/{user_id}/status",
    response_model=UserRead,
    summary="Hisobni bloklash/faollashtirish (admin)",
    responses={
        400: {"description": "O'zini bloklash mumkin emas"},
        403: {"description": "Faqat admin uchun"},
        404: {"description": _NOT_FOUND},
    },
)
async def update_status(
    user_id: int,
    data: UserStatusUpdate,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> User:
    if user_id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _SELF)

    user = await _get_user_or_404(user_id, db)
    user.is_active = data.is_active
    await db.commit()
    await db.refresh(user)
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Foydalanuvchini o'chirish (admin)",
    description="Foydalanuvchi o'chirilganda uning vazifalari ham o'chadi (ON DELETE CASCADE).",
    responses={
        400: {"description": "O'zini o'chirish mumkin emas"},
        403: {"description": "Faqat admin uchun"},
        404: {"description": _NOT_FOUND},
    },
)
async def delete_user(
    user_id: int,
    admin: User = Depends(admin_only),
    db: AsyncSession = Depends(get_db),
) -> None:
    if user_id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, _SELF)

    user = await _get_user_or_404(user_id, db)
    await db.delete(user)
    await db.commit()
