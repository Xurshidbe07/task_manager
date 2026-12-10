"""Server-rendered sahifalar: login, ro'yxatdan o'tish, dashboard, kanban, admin."""

from uuid import uuid4

import httpx
import pytest

from app.core.security import create_refresh_token
from tests.helpers import TEST_PASSWORD, auth_headers, cookie_dict, web_login


async def make_task(client: httpx.AsyncClient, user, title: str, status: str = "todo") -> dict:
    response = await client.post(
        "/api/v1/tasks",
        json={"title": title, "status": status},
        headers=auth_headers(user),
    )
    assert response.status_code == 201, response.text
    return response.json()


# ------------------------------------------------------------------ kirish


async def test_index_redirects_by_session(client: httpx.AsyncClient, user_factory) -> None:
    anonymous = await client.get("/")
    assert anonymous.status_code == 303
    assert anonymous.headers["location"] == "/login"

    user = await user_factory()
    await web_login(client, user.email)
    authorized = await client.get("/")
    assert authorized.status_code == 303
    assert authorized.headers["location"] == "/dashboard"


async def test_login_page_and_notice(client: httpx.AsyncClient) -> None:
    page = await client.get("/login")
    assert page.status_code == 200
    assert "TaskFlow UZ" in page.text
    assert 'name="password"' in page.text

    register = await client.get("/login", params={"mode": "register"})
    assert register.status_code == 200
    assert 'name="password_confirm"' in register.text

    registered = await client.get("/login", params={"registered": 1})
    assert "Hisob yaratildi" in registered.text


async def test_login_page_redirects_authenticated_user(
    client: httpx.AsyncClient, user_factory
) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    response = await client.get("/login")

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"


async def test_login_sets_httponly_cookies(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    response = await client.post(
        "/login",
        data={"email": user.email, "password": TEST_PASSWORD},
    )

    assert response.status_code == 303
    cookies = cookie_dict(response)
    assert set(cookies) == {"tm_access", "tm_refresh"}

    set_cookie = " | ".join(response.headers.get_list("set-cookie")).lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie


async def test_login_errors(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    empty = await client.post("/login", data={"email": "", "password": ""})
    wrong = await client.post("/login", data={"email": user.email, "password": "wrong-password"})

    assert empty.status_code == 400
    assert "Email va parolni kiriting" in empty.text
    assert wrong.status_code == 401
    assert "Email yoki parol" in wrong.text


async def test_login_honors_safe_next_path(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    safe = await client.post(
        "/login",
        data={"email": user.email, "password": TEST_PASSWORD, "next": "/board"},
    )
    unsafe = await client.post(
        "/login",
        data={
            "email": user.email,
            "password": TEST_PASSWORD,
            "next": "//evil.example/steal",
        },
    )

    assert safe.headers["location"] == "/board"
    assert unsafe.headers["location"] == "/dashboard"


async def test_login_rejects_cross_origin_post(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    response = await client.post(
        "/login",
        data={"email": user.email, "password": TEST_PASSWORD},
        headers={"Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert "boshqa saytdan" in response.json()["detail"]


async def test_logout_clears_cookies(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await web_login(client, user.email)

    response = await client.post("/logout")

    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    set_cookie = " ".join(response.headers.get_list("set-cookie")).lower()
    assert "tm_access=" in set_cookie
    assert "max-age=0" in set_cookie


# ------------------------------------------------------------------ ro'yxatdan o'tish


async def test_register_logs_user_in(client: httpx.AsyncClient) -> None:
    email = f"web-{uuid4().hex[:8]}@example.com"

    response = await client.post(
        "/register",
        data={
            "username": "Web Foydalanuvchi",
            "email": email,
            "password": TEST_PASSWORD,
            "password_confirm": TEST_PASSWORD,
        },
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/dashboard"

    client.cookies.update(cookie_dict(response))
    dashboard = await client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Web Foydalanuvchi" in dashboard.text


@pytest.mark.parametrize(
    ("form", "message"),
    [
        (
            {"username": "A", "email": "a@example.com", "password": TEST_PASSWORD},
            "kamida 2 belgidan",
        ),
        (
            {"username": "Valid", "email": "", "password": TEST_PASSWORD},
            "Email kiriting",
        ),
        (
            {"username": "Valid", "email": "a@example.com", "password": "1234567"},
            "kamida 8 belgidan",
        ),
        (
            {
                "username": "Valid",
                "email": "a@example.com",
                "password": "a" * 80,
                "password_confirm": "a" * 80,
            },
            "72 baytdan",
        ),
        (
            {
                "username": "Valid",
                "email": "a@example.com",
                "password": TEST_PASSWORD,
                "password_confirm": "other-password",
            },
            "Parollar mos kelmadi",
        ),
    ],
)
async def test_register_validation(client: httpx.AsyncClient, form, message: str) -> None:
    form.setdefault("password_confirm", form["password"])

    response = await client.post("/register", data=form)

    assert response.status_code == 400
    assert message in response.text


async def test_duplicate_registration_is_reported(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()

    response = await client.post(
        "/register",
        data={
            "username": "Dublikat",
            "email": user.email,
            "password": TEST_PASSWORD,
            "password_confirm": TEST_PASSWORD,
        },
    )

    assert response.status_code == 409
    assert "allaqachon" in response.text


async def test_register_page_redirects_to_login(client: httpx.AsyncClient) -> None:
    response = await client.get("/register", params={"next": "/board"})

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?mode=register")
    assert "next=%2Fboard" in response.headers["location"]


# ------------------------------------------------------------------ himoyalangan sahifalar


@pytest.mark.parametrize("path", ["/dashboard", "/board", "/admin/users"])
async def test_pages_require_login(client: httpx.AsyncClient, path: str) -> None:
    response = await client.get(path)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?next=")


async def test_expired_session_clears_cookies(client: httpx.AsyncClient) -> None:
    client.cookies.update({"tm_refresh": "not-a-token"})
    response = await client.get("/dashboard")

    assert response.status_code == 303
    assert response.headers["location"].startswith("/login?next=")
    set_cookie = " ".join(response.headers.get_list("set-cookie")).lower()
    assert "max-age=0" in set_cookie


async def test_expired_access_is_refreshed_automatically(
    client: httpx.AsyncClient, user_factory
) -> None:
    user = await user_factory()
    client.cookies.update(
        {
            "tm_access": "expired-token",
            "tm_refresh": create_refresh_token(user.id),
        }
    )

    response = await client.get("/dashboard")

    assert response.status_code == 200
    set_cookie = " ".join(response.headers.get_list("set-cookie")).lower()
    assert "tm_access=" in set_cookie


# ------------------------------------------------------------------ dashboard va kanban


async def test_dashboard_lists_tasks_and_stats(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory(username="Ali Valiyev")
    await make_task(client, user, "Rejadagi vazifa", "todo")
    await make_task(client, user, "Bajarilgan vazifa", "done")
    await web_login(client, user.email)

    response = await client.get("/dashboard")

    assert response.status_code == 200
    assert "Ali Valiyev" in response.text
    assert "Rejadagi vazifa" in response.text
    assert "Bajarilgan vazifa" in response.text


async def test_dashboard_applies_status_filter(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await make_task(client, user, "Rejada qolgan", "todo")
    await make_task(client, user, "Tugallangan ish", "done")
    await web_login(client, user.email)

    filtered = await client.get("/dashboard", params={"status": "done"})
    searched = await client.get("/dashboard", params={"search": "qolgan"})
    invalid = await client.get("/dashboard", params={"status": "nonsense"})

    assert "Tugallangan ish" in filtered.text
    assert "Rejada qolgan" not in filtered.text
    assert "Rejada qolgan" in searched.text
    assert "Tugallangan ish" not in searched.text
    assert invalid.status_code == 200


async def test_dashboard_paginates(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    for index in range(10):
        await make_task(client, user, f"Vazifa {index:02d}")
    await web_login(client, user.email)

    first = await client.get("/dashboard")
    second = await client.get("/dashboard", params={"page": 2})

    assert first.status_code == second.status_code == 200
    assert "Vazifa 09" in first.text
    assert "Vazifa 09" not in second.text


async def test_board_renders_three_columns(client: httpx.AsyncClient, user_factory) -> None:
    user = await user_factory()
    await make_task(client, user, "Rejadagi", "todo")
    await make_task(client, user, "Jarayondagi", "in_progress")
    await make_task(client, user, "Bajarilgan", "done")
    await web_login(client, user.email)

    response = await client.get("/board", params={"search": ""})

    assert response.status_code == 200
    for text in ("Rejadagi", "Jarayondagi", "Bajarilgan", "Kanban"):
        assert text in response.text


async def test_admin_dashboard_shows_other_users_tasks(
    client: httpx.AsyncClient, user_factory
) -> None:
    admin = await user_factory(role="admin", username="Admin Person")
    owner = await user_factory(username="Owner Person")
    await make_task(client, owner, "Boshqa odamning vazifasi")
    await web_login(client, admin.email)

    dashboard = await client.get("/dashboard")
    board = await client.get("/board")

    assert "Boshqa odamning vazifasi" in dashboard.text
    assert "Owner Person" in dashboard.text
    assert "Boshqa odamning vazifasi" in board.text


async def test_admin_users_page(client: httpx.AsyncClient, user_factory) -> None:
    admin = await user_factory(role="admin", username="Bosh Admin")
    target = await user_factory(username="Qidiriladigan Odam")
    await web_login(client, admin.email)

    page = await client.get("/admin/users")
    searched = await client.get("/admin/users", params={"search": "Qidiriladigan"})

    assert page.status_code == 200
    assert "Qidiriladigan Odam" in page.text
    assert "Bosh Admin" in page.text
    assert target.username in searched.text

    regular = await user_factory(username="Oddiy Odam")
    await web_login(client, regular.email)
    forbidden = await client.get("/admin/users")
    assert forbidden.status_code == 403
    assert "Ruxsat" in forbidden.text
