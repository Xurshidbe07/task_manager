"""Web yordamchilari: xavfsiz redirect, xato matnlari, shablon filtrlari."""

from datetime import datetime

import httpx
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.main import app, unhandled_exception_handler
from app.web.client import (
    error_message,
    login_redirect,
    safe_next_path,
    verify_same_origin,
)
from app.web.templates import (
    avatar_class,
    format_date,
    greeting_for,
    initials,
    percent,
    today_label,
)


def make_request(path: str, headers: dict[str, str] | None = None) -> Request:
    raw_headers = [(b"host", b"testserver")]
    for key, value in (headers or {}).items():
        raw_headers.append((key.lower().encode(), value.encode()))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"page=2",
            "root_path": "",
            "headers": raw_headers,
            "client": ("testclient", 123),
            "server": ("testserver", 80),
            "app": app,
            "router": app.router,
            "session": {},
        }
    )


# ------------------------------------------------------------------ redirect


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "/dashboard"),
        ("", "/dashboard"),
        ("dashboard", "/dashboard"),
        ("/board", "/board"),
        ("/dashboard?page=2", "/dashboard?page=2"),
        ("//evil.example", "/dashboard"),
        ("https://evil.example", "/dashboard"),
        ("/ok\\evil", "/dashboard"),
        ("/ok\nevil", "/dashboard"),
    ],
)
def test_safe_next_path(value: str | None, expected: str) -> None:
    assert safe_next_path(value) == expected


def test_login_redirect_keeps_path_and_query() -> None:
    response = login_redirect(make_request("/dashboard"))

    assert response.status_code == 303
    assert response.headers["location"] == "/login?next=%2Fdashboard%3Fpage%3D2"


# ------------------------------------------------------------------ CSRF


def test_verify_same_origin_allows_missing_or_matching_origin() -> None:
    verify_same_origin(make_request("/login"))
    verify_same_origin(make_request("/login", {"origin": "http://testserver"}))


def test_verify_same_origin_rejects_foreign_origin() -> None:
    with pytest.raises(HTTPException) as error:
        verify_same_origin(make_request("/login", {"origin": "http://evil.example"}))

    assert error.value.status_code == 403


# ------------------------------------------------------------------ xato matnlari


def test_error_message_prefers_plain_detail() -> None:
    response = httpx.Response(409, json={"detail": " Bu email band "})

    assert error_message(response) == "Bu email band"


def test_error_message_formats_validation_errors() -> None:
    response = httpx.Response(
        422,
        json={
            "detail": [
                {"loc": ["body", "email"], "type": "value_error", "msg": "bad"},
                {"loc": ["body", "title"], "type": "missing", "msg": "required"},
                {"loc": ["body", "password"], "type": "string_too_short", "msg": "short"},
                {"loc": ["body", "status"], "type": "enum", "msg": "bad enum"},
                {"loc": ["body", "unknown"], "type": "custom", "msg": "Custom message"},
                {"loc": [], "type": "custom", "msg": "Muammo"},
                "not-a-dict",
            ]
        },
    )

    message = error_message(response)

    assert "Email noto'g'ri kiritilgan" in message
    assert "Sarlavha to'ldirilishi shart" in message
    assert "Parol juda qisqa" in message
    assert "Holat uchun qiymat noto'g'ri" in message
    assert "Custom message" in message
    assert "Muammo" in message


def test_error_message_handles_unexpected_payloads() -> None:
    not_json = httpx.Response(500, text="<html>boom</html>")
    list_payload = httpx.Response(500, json=["a"])
    empty_detail = httpx.Response(422, json={"detail": []})

    assert "Server xatosi" in error_message(not_json)
    assert error_message(list_payload) == "Kutilmagan xatolik yuz berdi"
    assert error_message(empty_detail) == "Kutilmagan xatolik yuz berdi"


# ------------------------------------------------------------------ shablon filtrlari


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "?"),
        ("", "?"),
        ("ali", "AL"),
        ("Ali Valiyev", "AV"),
        ("Ali Bek Valiyev", "AV"),
        ("!!", "?"),
        ("A! B?", "AB"),
    ],
)
def test_initials(value: str | None, expected: str) -> None:
    assert initials(value) == expected


def test_avatar_class_is_stable_and_bounded() -> None:
    assert avatar_class(0) == avatar_class("0")
    assert avatar_class(6) == avatar_class(0)
    assert avatar_class(None) == avatar_class(0)
    assert avatar_class("abc") == avatar_class(0)


def test_format_date() -> None:
    assert format_date(None) == "—"
    assert format_date("2026-12-04T10:00:00Z") == "04.12.2026"
    assert format_date(datetime(2026, 12, 4)) == "04.12.2026"
    assert format_date("not-a-date") == "not-a-date"


def test_greeting_and_today_label() -> None:
    assert greeting_for(datetime(2026, 12, 4, 8)) == "Xayrli tong"
    assert greeting_for(datetime(2026, 12, 4, 14)) == "Xayrli kun"
    assert greeting_for(datetime(2026, 12, 4, 21)) == "Xayrli kech"
    assert today_label(datetime(2026, 12, 4)) == "04.12.2026, juma"


def test_percent() -> None:
    assert percent(0, 0) == 0
    assert percent(1, 3) == 33
    assert percent(3, 3) == 100


# ------------------------------------------------------------------ xato sahifalari


async def test_unknown_page_returns_html_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/bunday-sahifa-yoq")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")
    assert "Sahifa topilmadi" in response.text


async def test_unknown_api_path_returns_json_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/bunday-yoq")

    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"


async def test_security_headers(client: httpx.AsyncClient) -> None:
    page = await client.get("/login")
    docs = await client.get("/docs")
    dashboard = await client.get("/dashboard")

    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["x-frame-options"] == "DENY"
    assert "content-security-policy" not in docs.headers
    assert dashboard.headers["cache-control"] == "no-store"


async def test_unhandled_exception_returns_html_for_pages() -> None:
    response = await unhandled_exception_handler(make_request("/boom"), RuntimeError("boom"))

    assert response.status_code == 500
    assert b"Server xatosi" in response.body


async def test_unhandled_exception_returns_json_for_api() -> None:
    response = await unhandled_exception_handler(make_request("/api/v1/boom"), RuntimeError())

    assert response.status_code == 500
    assert response.body == b'{"detail":"Ichki server xatosi"}'
