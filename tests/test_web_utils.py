"""Web layer yordamchi funksiyalari uchun testlar."""

from datetime import datetime

import httpx
import pytest

from app.web.client import error_message, safe_next_path
from app.web.templates import avatar_class, format_date, initials, percent


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "/dashboard"),
        ("", "/dashboard"),
        ("/board", "/board"),
        ("/dashboard?status=todo", "/dashboard?status=todo"),
        ("//evil.example", "/dashboard"),
        ("http://evil.example", "/dashboard"),
        ("/\\evil.example", "/dashboard"),
        ("/dashboard\nSet-Cookie: evil=1", "/dashboard"),
    ],
)
def test_safe_next_path(value: str | None, expected: str) -> None:
    assert safe_next_path(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Ali Valiyev", "AV"),
        ("ali", "AL"),
        ("O'ktam Karimov", "OK"),
        ("", "?"),
        (None, "?"),
    ],
)
def test_initials(value: str | None, expected: str) -> None:
    assert initials(value) == expected


def test_avatar_class_is_stable() -> None:
    assert avatar_class(1) == avatar_class(7)
    assert avatar_class("3").startswith("bg-")
    assert avatar_class(None).startswith("bg-")


def test_format_date_handles_iso_and_datetime() -> None:
    assert format_date("2026-12-04T10:00:00Z") == "04.12.2026"
    assert format_date(datetime(2026, 1, 2, 9, 30)) == "02.01.2026"
    assert format_date(None) == "—"
    assert format_date("not-a-date") == "not-a-date"


def test_percent() -> None:
    assert percent(0, 0) == 0
    assert percent(2, 4) == 50
    assert percent(1, 3) == 33


def test_error_message_prefers_detail_string() -> None:
    response = httpx.Response(401, json={"detail": "Email yoki parol noto'g'ri"})
    assert error_message(response) == "Email yoki parol noto'g'ri"


def test_error_message_translates_validation_error() -> None:
    response = httpx.Response(
        422,
        json={
            "detail": [
                {
                    "loc": ["body", "password"],
                    "msg": "String should have at least 8 characters",
                    "type": "string_too_short",
                }
            ]
        },
    )
    assert error_message(response) == "Parol juda qisqa"


def test_error_message_fallback() -> None:
    response = httpx.Response(500, text="boom")
    assert "Server xatosi" in error_message(response)
