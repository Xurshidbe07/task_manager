"""Security helpers: bcrypt hashing and JWT behaviour."""

from datetime import timedelta

import jwt
import pytest

from app.core import security
from app.core.config import settings

# ------------------------------------------------------------------ parollar


def test_hash_is_not_plaintext():
    hashed = security.hash_password("secret123")
    assert hashed != "secret123"
    assert hashed.startswith("$2")


def test_verify_password_roundtrip():
    hashed = security.hash_password("secret123")

    assert security.verify_password("secret123", hashed) is True
    assert security.verify_password("wrong-pass", hashed) is False


def test_same_password_gives_different_hashes():
    # salt har safar boshqacha bo'lishi kerak
    assert security.hash_password("same-pass") != security.hash_password("same-pass")


def test_too_long_password_is_rejected():
    with pytest.raises(ValueError):
        security.hash_password("a" * (security.BCRYPT_MAX_BYTES + 1))


def test_garbage_hash_is_not_a_match():
    assert security.verify_password("any-pass", "not-a-bcrypt-hash") is False


# ---------------------------------------------------------------------- JWT


def test_access_token_roundtrip():
    token = security.create_access_token(42)

    payload = security.decode_token(token, "access")

    assert payload["sub"] == "42"
    assert payload["type"] == "access"
    assert payload["jti"]
    assert security.get_subject(payload) == 42


def test_refresh_token_cannot_be_used_as_access():
    token = security.create_refresh_token(42)

    with pytest.raises(security.TokenError):
        security.decode_token(token, "access")


def test_access_token_cannot_be_used_as_refresh():
    token = security.create_access_token(42)

    with pytest.raises(security.TokenError):
        security.decode_token(token, "refresh")


def test_tampered_token_is_rejected():
    token = security.create_access_token(42) + "x"

    with pytest.raises(security.TokenError):
        security.decode_token(token, "access")


def test_expired_token_is_rejected():
    token = security._create_token(42, "access", timedelta(seconds=-1))

    with pytest.raises(security.TokenError):
        security.decode_token(token, "access")


def test_token_pair_has_both_types():
    access, refresh = security.create_token_pair(7)

    assert security.decode_token(access, "access")["sub"] == "7"
    assert security.decode_token(refresh, "refresh")["sub"] == "7"


def test_get_subject_requires_sub():
    with pytest.raises(security.TokenError):
        security.get_subject({"type": "access"})


def test_get_subject_requires_numeric_sub():
    with pytest.raises(security.TokenError):
        security.get_subject({"sub": "not-a-number"})


def test_token_without_subject_is_rejected():
    token = jwt.encode({"type": "access"}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

    with pytest.raises(security.TokenError):
        security.decode_token(token, "access")
