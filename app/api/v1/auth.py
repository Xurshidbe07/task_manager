"""Authentication endpoints: register, login, refresh."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.schemas.token import RefreshRequest, TokenPair, TokenResponse
from app.schemas.user import UserCreate, UserLogin, UserRead

router = APIRouter()

_EMAIL_TAKEN = "Bu email allaqachon ro'yxatdan o'tgan"
_BAD_CREDENTIALS = "Email yoki parol noto'g'ri"


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ro'yxatdan o'tish",
    description="Yangi foydalanuvchi yaratadi. Rol har doim `user` bo'ladi.",
    responses={409: {"description": "Email allaqachon band"}},
)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)) -> User:
    email = str(data.email).lower()

    if await db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, _EMAIL_TAKEN)

    user = User(
        username=data.username.strip(),
        email=email,
        password=security.hash_password(data.password),
        role=Role.USER,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError as exc:
        # Ikki bir xil so'rov bir vaqtda kelganda UNIQUE cheklovi ishga tushadi.
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, _EMAIL_TAKEN) from exc

    await db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Token olish",
    description="Email va parol to'g'ri bo'lsa access + refresh token qaytaradi.",
    responses={401: {"description": "Email yoki parol noto'g'ri"}},
)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)) -> TokenPair:
    user = await db.scalar(select(User).where(User.email == str(data.email).lower()))

    # user yo'q bo'lsa ham bir xil xabar: email mavjudligini oshkor qilmaymiz.
    if user is None or not security.verify_password(data.password, user.password):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            _BAD_CREDENTIALS,
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Parol to'g'ri, lekin hisob bloklangan.
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Hisob faol emas")

    access, refresh = security.create_token_pair(user.id)
    return TokenPair(access_token=access, refresh_token=refresh)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Access tokenni yangilash",
    description="Refresh token bilan yangi access token oladi.",
    responses={401: {"description": "Refresh token yaroqsiz"}},
)
async def refresh(data: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    try:
        payload = security.decode_token(data.refresh_token, "refresh")
        user_id = security.get_subject(payload)
    except security.TokenError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Refresh token yaroqsiz",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Foydalanuvchi topilmadi yoki faol emas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(access_token=security.create_access_token(user_id))
