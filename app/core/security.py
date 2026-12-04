"""Parol hashlash va JWT bilan ishlash.

Bu modul HTTP haqida hech narsa bilmaydi: u faqat "parolni hashla",
"tokenni yarat", "tokenni tekshir" amallarini bajaradi. `HTTPException`
bunday joyda ishlatilmaydi — xatoni `TokenError` sifatida qaytaramiz,
uni HTTP qatlami (deps.py) 401 ga aylantiradi.
"""

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import bcrypt
import jwt

from app.core.config import settings

TokenType = Literal["access", "refresh"]

# bcrypt faqat birinchi 72 baytni hisobga oladi; 5.x versiyada undan uzun
# parol ValueError beradi. Shuning uchun ochiq tekshiramiz.
BCRYPT_MAX_BYTES = 72


class TokenError(Exception):
    """JWT yo'q, buzuq, muddati o'tgan yoki noto'g'ri turdagi bo'lsa."""


# ---------------------------------------------------------------- parollar


def hash_password(password: str) -> str:
    """Parolni bcrypt hash (salt bilan) ga aylantiradi."""
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Parol {BCRYPT_MAX_BYTES} baytdan oshmasligi kerak")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    """Ochiq parolni hash bilan solishtiradi (doimiy vaqtli)."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except (ValueError, TypeError):
        # Buzilgan yoki noto'g'ri formatdagi hash — "mos emas" deb hisoblaymiz.
        return False


# ------------------------------------------------------------------- JWT


def _create_token(subject: str | int, token_type: TokenType, expires_delta: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(subject),
        "type": token_type,
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_access_token(subject: str | int) -> str:
    """Qisqa muddatli token — har so'rovda `Authorization` sarlavhasida."""
    return _create_token(
        subject,
        "access",
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(subject: str | int) -> str:
    """Uzoq muddatli token — faqat `/auth/refresh` uchun."""
    return _create_token(
        subject,
        "refresh",
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def create_token_pair(subject: str | int) -> tuple[str, str]:
    """login javobi uchun (access, refresh)."""
    return create_access_token(subject), create_refresh_token(subject)


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    """Tokenni tekshiradi va payload qaytaradi.

    `expected_type` majburiy: refresh token bilan oddiy endpointga kirib
    bo'lmasligi (va aksincha) uchun.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Token muddati o'tgan") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Token yaroqsiz") from exc

    if payload.get("type") != expected_type:
        raise TokenError(f"{expected_type} token kutilgan edi")

    if not payload.get("sub"):
        raise TokenError("Tokenda subject yo'q")

    return payload


def get_subject(payload: dict[str, Any]) -> int:
    """Payloaddagi `sub` ni int (user id) ga aylantiradi."""
    try:
        return int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("Tokendagi subject yaroqsiz") from exc
