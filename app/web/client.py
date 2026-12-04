"""Web layer helpers: HttpOnly cookie session and internal API calls.

Brauzer JWT'ni ko'rmaydi: tokenlar HttpOnly cookie'da saqlanadi, sahifalar esa
ichki HTTP API'ga murojaat qiladi. Shu tufayli biznes-logika bir joyda — API'da.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from fastapi import HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import settings

ACCESS_COOKIE = "tm_access"
REFRESH_COOKIE = "tm_refresh"
API_BASE = "http://taskflow.internal"


@dataclass(slots=True)
class WebSession:
    """Joriy brauzer sessiyasi va (kerak bo'lsa) yangilangan access token."""

    user: dict[str, Any] | None = None
    access_token: str | None = None
    refreshed_access: str | None = None


def get_client(request: Request) -> httpx.AsyncClient:
    """Ilova umrbod yashaydigan bitta HTTP klientni qaytaradi.

    Klient `lifespan` da yaratiladi. Testlar kabi `lifespan` ishlamaydigan
    holatlar uchun zaxira klient yaratiladi.
    """
    client = getattr(request.app.state, "api_client", None)
    if client is None:
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=request.app),
            base_url=API_BASE,
            timeout=httpx.Timeout(10.0),
        )
        request.app.state.api_client = client
    return client


def auth_headers(access_token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"} if access_token else {}


async def authenticate(request: Request) -> WebSession:
    """Cookie'dagi tokenni tekshiradi, kerak bo'lsa refresh qiladi."""
    access = request.cookies.get(ACCESS_COOKIE)
    refresh = request.cookies.get(REFRESH_COOKIE)
    if not access and not refresh:
        return WebSession()

    client = get_client(request)
    try:
        if access:
            me = await client.get("/api/v1/users/me", headers=auth_headers(access))
            if me.status_code == 200:
                return WebSession(user=me.json(), access_token=access)

        if not refresh:
            return WebSession()

        refreshed = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh},
        )
        if refreshed.status_code != 200:
            return WebSession()

        new_access = refreshed.json().get("access_token")
        if not new_access:
            return WebSession()

        me = await client.get("/api/v1/users/me", headers=auth_headers(new_access))
        if me.status_code != 200:
            return WebSession()

        return WebSession(
            user=me.json(),
            access_token=new_access,
            refreshed_access=new_access,
        )
    except (httpx.HTTPError, ValueError):
        return WebSession()


def _cookie_secure() -> bool:
    return settings.ENV not in {"local", "dev", "test"}


def set_auth_cookies(response: Response, access: str, refresh: str | None = None) -> None:
    """Tokenlarni HttpOnly + SameSite=Lax cookie sifatida o'rnatadi."""
    response.set_cookie(
        ACCESS_COOKIE,
        access,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        path="/",
    )
    if refresh is not None:
        response.set_cookie(
            REFRESH_COOKIE,
            refresh,
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
            httponly=True,
            samesite="lax",
            secure=_cookie_secure(),
            path="/",
        )


def set_access_cookie(response: Response, access: str) -> None:
    response.set_cookie(
        ACCESS_COOKIE,
        access,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(),
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/")


def login_redirect(request: Request) -> RedirectResponse:
    """Login sahifasiga qaytaradi va qaytish manzilini saqlaydi."""
    target = request.url.path
    if request.url.query:
        target = f"{target}?{request.url.query}"
    return RedirectResponse(f"/login?next={quote(target, safe='')}", status_code=303)


def safe_next_path(value: str | None) -> str:
    """Ochiq redirect'dan himoya: faqat sayt ichidagi yo'llarga ruxsat."""
    if not value or not value.startswith("/") or value.startswith("//"):
        return "/dashboard"
    if "\\" in value or "\n" in value or "\r" in value:
        return "/dashboard"
    return value


def verify_same_origin(request: Request) -> None:
    """CSRF himoyasi: Origin boshqa domenga ishora qilsa, so'rovni rad etadi.

    Cookie'lar SameSite=Lax, shuning uchun cross-site POST'lar cookie'ni
    yubormaydi. Qo'shimcha qatlam sifatida Origin'ni tekshiramiz.
    """
    origin = request.headers.get("origin")
    if not origin:
        return
    if urlsplit(origin).netloc != request.headers.get("host", ""):
        raise HTTPException(status_code=403, detail="So'rov boshqa saytdan yuborilgan")


_FIELD_LABELS = {
    "username": "Foydalanuvchi nomi",
    "email": "Email",
    "password": "Parol",
    "title": "Sarlavha",
    "description": "Izoh",
    "status": "Holat",
    "role": "Rol",
    "is_active": "Holat",
}

_TYPE_MESSAGES = {
    "missing": "{field} to'ldirilishi shart",
    "string_too_short": "{field} juda qisqa",
    "string_too_long": "{field} juda uzun",
    "string_type": "{field} matn bo'lishi kerak",
    "value_error": "{field} noto'g'ri kiritilgan",
    "email": "{field} formati noto'g'ri",
    "enum": "{field} uchun qiymat noto'g'ri",
    "int_parsing": "{field} butun son bo'lishi kerak",
}


def error_message(response: httpx.Response) -> str:
    """API xatosini foydalanuvchiga tushunarli o'zbekcha matnga aylantiradi."""
    try:
        payload = response.json()
    except ValueError:
        return "Server xatosi. Keyinroq qayta urinib ko'ring."

    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, str) and detail.strip():
        return detail.strip()

    if isinstance(detail, list):
        messages: list[str] = []
        for item in detail:
            if not isinstance(item, dict):
                continue
            location = [
                str(part) for part in item.get("loc", []) if part not in {"body", "query", "path"}
            ]
            field = _FIELD_LABELS.get(location[-1], location[-1]) if location else ""
            template = _TYPE_MESSAGES.get(item.get("type", ""))
            if template:
                message = template.format(field=field) if field else "Ma'lumot noto'g'ri"
            else:
                message = item.get("msg") or "Ma'lumot noto'g'ri"
            messages.append(str(message))
        if messages:
            return "; ".join(dict.fromkeys(messages))

    return "Kutilmagan xatolik yuz berdi"
