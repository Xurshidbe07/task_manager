"""Testlar uchun umumiy yordamchilar."""

import httpx

from app.core.security import create_access_token, hash_password
from app.models.user import User

TEST_PASSWORD = "secret123"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def cookie_dict(response: httpx.Response) -> dict[str, str]:
    """Javobdagi Set-Cookie qiymatlarini oddiy dict ko'rinishida qaytaradi."""
    return {cookie.name: cookie.value for cookie in response.cookies.jar}


async def web_login(
    client: httpx.AsyncClient,
    email: str,
    password: str = TEST_PASSWORD,
) -> dict[str, str]:
    """Brauzer login formasi orqali kirib, cookie'larni qaytaradi.

    Cookie'lar klientga ham o'rnatiladi, shuning uchun keyingi so'rovlar
    avtomatik avtorizatsiya qilinadi.
    """
    response = await client.post("/login", data={"email": email, "password": password})
    assert response.status_code == 303, response.text
    assert response.headers["location"] == "/dashboard"

    cookies = cookie_dict(response)
    client.cookies.update(cookies)
    return cookies
