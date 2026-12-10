"""Admin foydalanuvchi boshqaruvi va RBAC testlari."""

import httpx

from app.core.security import create_access_token
from app.models.enums import Role
from app.models.task import Task
from app.models.user import User
from tests.helpers import auth_headers, bearer


async def test_admin_endpoints_are_forbidden_for_regular_users(
    client: httpx.AsyncClient, user_factory
) -> None:
    user = await user_factory()
    other = await user_factory()
    headers = auth_headers(user)

    responses = [
        await client.get("/api/v1/users", headers=headers),
        await client.get(f"/api/v1/users/{other.id}", headers=headers),
        await client.patch(
            f"/api/v1/users/{other.id}/role", json={"role": "admin"}, headers=headers
        ),
        await client.patch(
            f"/api/v1/users/{other.id}/status", json={"is_active": False}, headers=headers
        ),
        await client.delete(f"/api/v1/users/{other.id}", headers=headers),
    ]

    for response in responses:
        assert response.status_code == 403


async def test_admin_lists_searches_and_reads_users(
    client: httpx.AsyncClient, user_factory
) -> None:
    admin = await user_factory(role=Role.ADMIN, username="Admin One")
    target = await user_factory(username="Target Person")
    headers = auth_headers(admin)

    listed = await client.get("/api/v1/users", headers=headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] >= 2
    assert all("password" not in item for item in body["items"])

    found = await client.get("/api/v1/users", params={"search": "Target"}, headers=headers)
    assert [item["id"] for item in found.json()["items"]] == [target.id]

    single = await client.get(f"/api/v1/users/{target.id}", headers=headers)
    assert single.status_code == 200
    assert single.json()["email"] == target.email

    missing = await client.get("/api/v1/users/999999", headers=headers)
    assert missing.status_code == 404


async def test_role_change_applies_immediately_without_new_token(
    client: httpx.AsyncClient, user_factory
) -> None:
    admin = await user_factory(role=Role.ADMIN)
    user = await user_factory()

    # Token olingan paytda rol hali `user` edi.
    old_headers = auth_headers(user)
    assert (await client.get("/api/v1/users", headers=old_headers)).status_code == 403

    promoted = await client.patch(
        f"/api/v1/users/{user.id}/role",
        json={"role": "admin"},
        headers=auth_headers(admin),
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"

    # Rol har so'rovda bazadan o'qiladi, shuning uchun eski token ham ishlaydi.
    assert (await client.get("/api/v1/users", headers=old_headers)).status_code == 200

    demoted = await client.patch(
        f"/api/v1/users/{user.id}/role",
        json={"role": "user"},
        headers=auth_headers(admin),
    )
    assert demoted.json()["role"] == "user"
    assert (await client.get("/api/v1/users", headers=old_headers)).status_code == 403


async def test_admin_cannot_change_self(client: httpx.AsyncClient, user_factory) -> None:
    admin = await user_factory(role=Role.ADMIN)
    headers = auth_headers(admin)

    demote = await client.patch(
        f"/api/v1/users/{admin.id}/role", json={"role": "user"}, headers=headers
    )
    block = await client.patch(
        f"/api/v1/users/{admin.id}/status", json={"is_active": False}, headers=headers
    )
    delete = await client.delete(f"/api/v1/users/{admin.id}", headers=headers)

    assert demote.status_code == 400
    assert block.status_code == 400
    assert delete.status_code == 400


async def test_blocking_user_revokes_access_immediately(
    client: httpx.AsyncClient, user_factory
) -> None:
    admin = await user_factory(role=Role.ADMIN)
    user = await user_factory()
    user_headers = auth_headers(user)

    assert (await client.get("/api/v1/users/me", headers=user_headers)).status_code == 200

    blocked = await client.patch(
        f"/api/v1/users/{user.id}/status",
        json={"is_active": False},
        headers=auth_headers(admin),
    )
    assert blocked.status_code == 200
    assert blocked.json()["is_active"] is False

    assert (await client.get("/api/v1/users/me", headers=user_headers)).status_code == 401

    unblocked = await client.patch(
        f"/api/v1/users/{user.id}/status",
        json={"is_active": True},
        headers=auth_headers(admin),
    )
    assert unblocked.status_code == 200
    assert (await client.get("/api/v1/users/me", headers=user_headers)).status_code == 200


async def test_deleting_user_removes_their_tasks(
    client: httpx.AsyncClient, user_factory, session_factory
) -> None:
    admin = await user_factory(role=Role.ADMIN)
    user = await user_factory()

    created = await client.post(
        "/api/v1/tasks",
        json={"title": "O'chib ketadigan vazifa"},
        headers=auth_headers(user),
    )
    assert created.status_code == 201

    deleted = await client.delete(f"/api/v1/users/{user.id}", headers=auth_headers(admin))
    assert deleted.status_code == 204

    async with session_factory() as db:
        assert await db.get(User, user.id) is None
        assert await db.get(Task, created.json()["id"]) is None

    # O'chirilgan foydalanuvchining eski tokeni ham endi ishlamaydi.
    stale_token = bearer(create_access_token(user.id))
    assert (await client.get("/api/v1/users/me", headers=stale_token)).status_code == 401
