"""Auth oqimi: register, login, refresh va bloklangan foydalanuvchi."""

from uuid import uuid4

import httpx

from app.core import security
from tests.helpers import TEST_PASSWORD, auth_headers, bearer


async def test_register_login_me_and_refresh(client: httpx.AsyncClient) -> None:
    email = f"auth-{uuid4().hex[:8]}@example.com"
    payload = {"username": "Ali Valiyev", "email": email, "password": TEST_PASSWORD}

    registered = await client.post("/api/v1/auth/register", json=payload)
    assert registered.status_code == 201

    body = registered.json()
    assert body["email"] == email
    assert body["role"] == "user"
    assert body["is_active"] is True
    assert "password" not in body

    logged_in = await client.post(
        "/api/v1/auth/login",
        json={"email": email.upper(), "password": TEST_PASSWORD},
    )
    assert logged_in.status_code == 200

    tokens = logged_in.json()
    assert tokens["token_type"] == "bearer"

    me = await client.get("/api/v1/users/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]

    refreshed = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200

    new_access = refreshed.json()["access_token"]
    assert new_access != tokens["access_token"]
    assert (await client.get("/api/v1/users/me", headers=bearer(new_access))).status_code == 200


async def test_duplicate_email_is_rejected(client: httpx.AsyncClient) -> None:
    email = f"dup-{uuid4().hex[:8]}@example.com"
    payload = {"username": "Dup User", "email": email, "password": TEST_PASSWORD}

    assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 201

    duplicate = await client.post("/api/v1/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert "email" in duplicate.json()["detail"].lower()


async def test_wrong_password_and_unknown_email_are_indistinguishable(
    client: httpx.AsyncClient,
) -> None:
    email = f"wrong-{uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/v1/auth/register",
        json={"username": "Wrong Pass", "email": email, "password": TEST_PASSWORD},
    )

    wrong = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "not-the-password"},
    )
    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": f"missing-{uuid4().hex[:8]}@example.com", "password": TEST_PASSWORD},
    )

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]


async def test_me_requires_access_token(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Token berilmagan"


async def test_refresh_rejects_access_token_and_garbage(client: httpx.AsyncClient) -> None:
    access = security.create_access_token(1)

    as_refresh = await client.post("/api/v1/auth/refresh", json={"refresh_token": access})
    garbage = await client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-jwt"})

    assert as_refresh.status_code == 401
    assert garbage.status_code == 401


async def test_blocked_user_cannot_login_or_use_tokens(
    client: httpx.AsyncClient, user_factory
) -> None:
    user = await user_factory(is_active=False)

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD},
    )
    me = await client.get("/api/v1/users/me", headers=auth_headers(user))
    refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": security.create_refresh_token(user.id)},
    )

    assert login.status_code == 403
    assert me.status_code == 401
    assert refresh.status_code == 401


async def test_registration_validates_input(client: httpx.AsyncClient) -> None:
    short_password = await client.post(
        "/api/v1/auth/register",
        json={
            "username": "Valid Name",
            "email": f"short-{uuid4().hex[:8]}@example.com",
            "password": "1234567",
        },
    )
    bad_email = await client.post(
        "/api/v1/auth/register",
        json={"username": "Valid Name", "email": "not-an-email", "password": TEST_PASSWORD},
    )

    assert short_password.status_code == 422
    assert bad_email.status_code == 422


async def test_health_and_readiness(client: httpx.AsyncClient) -> None:
    health = await client.get("/health")
    ready = await client.get("/ready")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "up"}
