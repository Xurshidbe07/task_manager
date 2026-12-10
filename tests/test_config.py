"""Sozlamalar: `DATABASE_URL` ni drayver uchun normallashtirish."""

import pytest

from app.core.config import Settings

BASE = {"SECRET_KEY": "x" * 32}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        (
            "postgresql://u:p@host/db?sslmode=require",
            "postgresql+psycopg://u:p@host/db?sslmode=require",
        ),
    ],
)
def test_database_url_is_normalized(value: str, expected: str) -> None:
    settings = Settings(**BASE, DATABASE_URL=value)

    assert expected == settings.DATABASE_URL
