"""FastAPI dependencies: current user and role checks.

Bu qatlam `TokenError` (core) ni HTTP javobiga aylantiradi — core modul
HTTP haqida bilmasligi kerak.
"""

from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User

# auto_error=False: token bo'lmasa ham biz o'zimiz bir xil 401 qaytaramiz.
bearer_scheme = HTTPBearer(auto_error=False, description="Access token")


def _unauthorized(detail: str = "Token yaroqsiz yoki yo'q") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Tokenni tekshiradi va bazadan joriy foydalanuvchini qaytaradi."""
    if credentials is None:
        raise _unauthorized("Token berilmagan")

    try:
        payload = security.decode_token(credentials.credentials, "access")
        user_id = security.get_subject(payload)
    except security.TokenError as exc:
        raise _unauthorized(str(exc)) from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Foydalanuvchi topilmadi yoki faol emas")

    return user


def require_role(*roles: Role) -> Callable[..., Any]:
    """Dependency factory: faqat ko'rsatilgan rollarga ruxsat beradi (403)."""
    allowed = {str(role) for role in roles}

    async def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu amal uchun ruxsat yo'q",
            )
        return user

    return checker
