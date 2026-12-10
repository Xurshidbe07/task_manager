"""Brauzer uchun `/web/api` proxy: cookie sessiya, maydon filtrlash, CSRF."""

import httpx
import pytest

from tests.helpers import auth_headers, web_login


async def test_proxy_requires_session(client: httpx.AsyncClient) -> None:
    response = await client.get("/web/api/tasks")

    assert response.status_code == 401
    assert response.json()["detail"] == "Avtorizatsiya kerak"


async def test_proxy_rejects_cross_origin(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    response = await client.post(
        "/web/api/tasks",
        json={"title": "CSRF urinishi"},
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403


async def test_task_crud_through_proxy(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    created = await client.post(
        "/web/api/tasks",
        json={"title": "Proxy vazifasi", "status": "todo"},
    )
    assert created.status_code == 201
    task = created.json()
    assert task["user_id"] == user.id

    listed = await client.get("/web/api/tasks", params={"search": "Proxy"})
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [task["id"]]

    updated = await client.patch(
        f"/web/api/tasks/{task['id']}",
        json={"status": "done"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "done"

    deleted = await client.delete(f"/web/api/tasks/{task['id']}")
    assert deleted.status_code == 204
    assert deleted.content == b""


async def test_proxy_forwards_only_allowed_fields(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    other = await user_factory()
    await web_login(client, user.email)

    created = await client.post(
        "/web/api/tasks",
        json={"title": "Maydon testi", "user_id": other.id, "role": "admin"},
    )

    assert created.status_code == 201
    assert created.json()["user_id"] == user.id


async def test_proxy_validates_json_body(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    broken = await client.post(
        "/web/api/tasks",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )
    array = await client.post("/web/api/tasks", json=["a", "b"])
    empty = await client.patch("/web/api/tasks/1", json={"unknown": 1})

    assert broken.status_code == 400
    assert "JSON noto'g'ri" in broken.json()["detail"]
    assert array.status_code == 400
    assert "obyekt" in array.json()["detail"]
    assert empty.status_code == 400
    assert "maydon yo'q" in empty.json()["detail"]


async def test_proxy_user_management(client: httpx.AsyncClient, user_factory) -> None:
    admin = await user_factory(role="admin")
    target = await user_factory()
    await web_login(client, admin.email)

    listed = await client.get("/web/api/users")
    assert listed.status_code == 200
    assert any(item["id"] == target.id for item in listed.json()["items"])

    role = await client.patch(
        f"/web/api/users/{target.id}/role",
        json={"role": "admin"},
    )
    assert role.status_code == 200
    assert role.json()["role"] == "admin"

    status = await client.patch(
        f"/web/api/users/{target.id}/status",
        json={"is_active": False},
    )
    assert status.status_code == 200
    assert status.json()["is_active"] is False

    deleted = await client.delete(f"/web/api/users/{target.id}")
    assert deleted.status_code == 204


async def test_proxy_respects_rbac(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    target = await user_factory()
    await web_login(client, user.email)

    responses = [
        await client.get("/web/api/users"),
        await client.patch(f"/web/api/users/{target.id}/role", json={"role": "admin"}),
        await client.patch(f"/web/api/users/{target.id}/status", json={"is_active": False}),
        await client.delete(f"/web/api/users/{target.id}"),
    ]

    assert [response.status_code for response in responses] == [403, 403, 403, 403]


@pytest.mark.parametrize("path", ["/web/api/tasks", "/web/api/users"])
async def test_proxy_returns_401_when_token_is_revoked(
    client: httpx.AsyncClient, user_factory, path: str
) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    # Admin foydalanuvchini bloklaydi — cookie hali bor, lekin token ishlamaydi.
    admin = await user_factory(role="admin")
    blocked = await client.patch(
        f"/api/v1/users/{user.id}/status",
        json={"is_active": False},
        headers=auth_headers(admin),
    )
    assert blocked.status_code == 200

    response = await client.get(path)

    assert response.status_code == 401
