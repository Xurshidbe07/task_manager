"""Task CRUD, egalik tekshiruvi, filtrlar va admin ko'rinishi testlari."""

import httpx
import pytest

from tests.helpers import auth_headers


async def create_task(client: httpx.AsyncClient, user, **overrides) -> dict:
    """Test foydalanuvchisi nomidan vazifa yaratadi."""
    payload = {"title": "Yangi vazifa", "description": None, "status": "todo"}
    payload.update(overrides)

    response = await client.post(
        "/api/v1/tasks",
        json=payload,
        headers=auth_headers(user),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def list_tasks(client: httpx.AsyncClient, user, **params) -> dict:
    response = await client.get(
        "/api/v1/tasks",
        params=params,
        headers=auth_headers(user),
    )
    assert response.status_code == 200, response.text
    return response.json()


# ------------------------------------------------------------------ auth


async def test_tasks_require_token(client: httpx.AsyncClient) -> None:
    for method, url in (
        ("get", "/api/v1/tasks"),
        ("post", "/api/v1/tasks"),
        ("get", "/api/v1/tasks/stats"),
        ("get", "/api/v1/tasks/1"),
        ("patch", "/api/v1/tasks/1"),
        ("delete", "/api/v1/tasks/1"),
    ):
        response = await getattr(client, method)(url)
        assert response.status_code == 401, f"{method.upper()} {url}"


# ------------------------------------------------------------------ CRUD


async def test_create_read_update_delete(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    created = await create_task(client, user, title="  Birinchi vazifa  ", description="Izoh")
    assert created["title"] == "Birinchi vazifa"  # bo'sh joylar olib tashlangan
    assert created["description"] == "Izoh"
    assert created["status"] == "todo"
    assert created["user_id"] == user.id

    fetched = await client.get(f"/api/v1/tasks/{created['id']}", headers=auth_headers(user))
    assert fetched.status_code == 200
    assert fetched.json() == created

    updated = await client.patch(
        f"/api/v1/tasks/{created['id']}",
        json={"status": "in_progress", "description": None},
        headers=auth_headers(user),
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "in_progress"
    assert updated.json()["description"] is None
    assert updated.json()["title"] == "Birinchi vazifa"  # tegilmagan

    deleted = await client.delete(f"/api/v1/tasks/{created['id']}", headers=auth_headers(user))
    assert deleted.status_code == 204

    missing = await client.get(f"/api/v1/tasks/{created['id']}", headers=auth_headers(user))
    assert missing.status_code == 404


async def test_create_validates_input(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    headers = auth_headers(user)

    for payload in (
        {"title": ""},
        {"title": "x" * 201},
        {"title": "Ok", "status": "unknown"},
    ):
        response = await client.post("/api/v1/tasks", json=payload, headers=headers)
        assert response.status_code == 422, payload

    created = await create_task(client, user)

    for payload in ({"title": None}, {"title": "   "}, {"status": None}):
        response = await client.patch(
            f"/api/v1/tasks/{created['id']}", json=payload, headers=headers
        )
        assert response.status_code == 422, payload


async def test_update_unknown_task_is_404(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    for method in ("get", "delete"):
        response = await getattr(client, method)("/api/v1/tasks/999999", headers=auth_headers(user))
        assert response.status_code == 404

    response = await client.patch(
        "/api/v1/tasks/999999", json={"title": "Yo'q"}, headers=auth_headers(user)
    )
    assert response.status_code == 404


# ------------------------------------------------------------------ egalik


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
async def test_other_users_task_returns_404(
    client: httpx.AsyncClient, user_factory, method: str
) -> None:
    owner = await user_factory()
    stranger = await user_factory()
    task = await create_task(client, owner, title="Maxfiy vazifa")

    kwargs = {"json": {"title": "O'g'irlash"}} if method == "patch" else {}
    response = await getattr(client, method)(
        f"/api/v1/tasks/{task['id']}",
        headers=auth_headers(stranger),
        **kwargs,
    )

    # 403 emas, 404: vazifa mavjudligini ham oshkor qilmaymiz.
    assert response.status_code == 404


async def test_list_and_stats_show_only_own_tasks(client: httpx.AsyncClient, user_factory) -> None:
    alice = await user_factory()
    bob = await user_factory()

    await create_task(client, alice, title="Alisa - todo", status="todo")
    await create_task(client, alice, title="Alisa - done", status="done")
    await create_task(client, bob, title="Bob - vazifa")

    # `owner_id` oddiy foydalanuvchi uchun e'tiborsiz qoldiriladi.
    listed = await list_tasks(client, bob, owner_id=alice.id)
    assert listed["total"] == 1
    assert {item["title"] for item in listed["items"]} == {"Bob - vazifa"}

    stats = await client.get("/api/v1/tasks/stats", headers=auth_headers(alice))
    assert stats.status_code == 200
    assert stats.json() == {"total": 2, "todo": 1, "in_progress": 0, "done": 1}


# ------------------------------------------------------------------ filtrlash


async def test_filters_search_sort_and_pagination(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    headers = auth_headers(user)

    await create_task(client, user, title="Bravo", description="ikkinchi", status="todo")
    await create_task(client, user, title="Alfa", description=None, status="done")
    await create_task(client, user, title="Charlie", description="alfa izoh", status="todo")

    todo = await list_tasks(client, user, status="todo")
    assert todo["total"] == 2

    # Qidiruv sarlavha va izoh bo'yicha, registrga sezgir emas.
    by_search = await list_tasks(client, user, search="ALFA")
    assert {item["title"] for item in by_search["items"]} == {"Alfa", "Charlie"}

    ascending = await list_tasks(client, user, sort="title")
    assert [item["title"] for item in ascending["items"]] == ["Alfa", "Bravo", "Charlie"]

    descending = await list_tasks(client, user, sort="-title")
    assert [item["title"] for item in descending["items"]] == ["Charlie", "Bravo", "Alfa"]

    page = await list_tasks(client, user, limit=2, offset=0, sort="title")
    next_page = await list_tasks(client, user, limit=2, offset=2, sort="title")
    assert page["total"] == next_page["total"] == 3
    assert [item["title"] for item in page["items"]] == ["Alfa", "Bravo"]
    assert [item["title"] for item in next_page["items"]] == ["Charlie"]

    invalid_limit = await client.get("/api/v1/tasks", params={"limit": 0}, headers=headers)
    invalid_sort = await client.get("/api/v1/tasks", params={"sort": "password"}, headers=headers)
    assert invalid_limit.status_code == 422
    assert invalid_sort.status_code == 422


# ------------------------------------------------------------------ admin


async def test_admin_sees_and_manages_all_tasks(client: httpx.AsyncClient, user_factory) -> None:
    admin = await user_factory(role="admin")
    alice = await user_factory()
    bob = await user_factory()

    alice_task = await create_task(client, alice, title="Alisa vazifasi")
    await create_task(client, bob, title="Bob vazifasi")

    listed = await list_tasks(client, admin)
    assert listed["total"] == 2
    assert {item["title"] for item in listed["items"]} == {
        "Alisa vazifasi",
        "Bob vazifasi",
    }

    only_alice = await list_tasks(client, admin, owner_id=alice.id)
    assert [item["title"] for item in only_alice["items"]] == ["Alisa vazifasi"]

    stats = await client.get("/api/v1/tasks/stats", headers=auth_headers(admin))
    assert stats.json()["total"] == 2

    patched = await client.patch(
        f"/api/v1/tasks/{alice_task['id']}",
        json={"status": "done"},
        headers=auth_headers(admin),
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "done"

    deleted = await client.delete(f"/api/v1/tasks/{alice_task['id']}", headers=auth_headers(admin))
    assert deleted.status_code == 204

    remaining = await list_tasks(client, admin)
    assert remaining["total"] == 1
    assert remaining["items"][0]["title"] == "Bob vazifasi"
