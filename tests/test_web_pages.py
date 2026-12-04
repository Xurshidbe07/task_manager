"""Web sahifalari uchun smoke testlar (tarmoq va DB talab qilinmaydi)."""

import httpx
import pytest

from app.main import app


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


async def test_login_page_renders(client: httpx.AsyncClient) -> None:
    response = await client.get("/login")

    assert response.status_code == 200
    assert "Hisobingizga kiring" in response.text
    assert "HttpOnly" in response.text
    assert "no-store" in response.headers["cache-control"]


async def test_register_tab_renders(client: httpx.AsyncClient) -> None:
    response = await client.get("/login", params={"mode": "register"})

    assert response.status_code == 200
    assert "Hisob yarating" in response.text
    assert "Parolni tasdiqlang" in response.text


async def test_root_redirects_guest_to_login(client: httpx.AsyncClient) -> None:
    response = await client.get("/", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/login"


async def test_dashboard_requires_session(client: httpx.AsyncClient) -> None:
    response = await client.get("/dashboard", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?next=")
    assert "%2Fdashboard" in response.headers["location"]


async def test_unknown_page_returns_html_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/bunday-sahifa-yoq")

    assert response.status_code == 404
    assert "Sahifa topilmadi" in response.text
    assert "text/html" in response.headers["content-type"]


async def test_security_headers_present(client: httpx.AsyncClient) -> None:
    response = await client.get("/login")
    csp = response.headers["content-security-policy"]

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
