"""Server-rendered pages: login, dashboard, kanban, admin."""

from __future__ import annotations

import asyncio
import math
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.config import settings
from app.core.security import BCRYPT_MAX_BYTES
from app.web.client import (
    WebSession,
    auth_headers,
    authenticate,
    clear_auth_cookies,
    error_message,
    get_client,
    login_redirect,
    safe_next_path,
    set_access_cookie,
    set_auth_cookies,
    verify_same_origin,
)
from app.web.templates import (
    APP_NAME,
    STATUS_META,
    base_context,
    percent,
    templates,
)

router = APIRouter(include_in_schema=False)

PAGE_SIZE = 8
BOARD_LIMIT = 100
USERS_PAGE_SIZE = 10


def _render(
    request: Request,
    name: str,
    context: dict[str, Any],
    session: WebSession | None = None,
    status_code: int = 200,
) -> Response:
    context.setdefault("request", request)
    response = templates.TemplateResponse(
        request=request,
        name=name,
        context=context,
        status_code=status_code,
    )
    if session and session.refreshed_access:
        set_access_cookie(response, session.refreshed_access)
    return response


def _expired(request: Request) -> RedirectResponse:
    response = login_redirect(request)
    clear_auth_cookies(response)
    return response


def _page_error(
    request: Request,
    session: WebSession,
    title: str,
    message: str,
    code: int = 503,
) -> Response:
    return _render(
        request,
        "error.html",
        {"code": code, "title": title, "message": message},
        session,
        code,
    )


def _login_context(
    mode: str,
    next_path: str,
    *,
    error: str | None = None,
    notice: str | None = None,
    values: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "mode": mode,
        "next_path": next_path,
        "error": error,
        "notice": notice,
        "values": values or {},
        "app_name": APP_NAME,
    }


@router.get("/", response_class=HTMLResponse)
async def index(request: Request) -> Response:
    session = await authenticate(request)
    if session.user is None:
        return RedirectResponse("/login", status_code=303)
    return RedirectResponse("/dashboard", status_code=303)


@router.get("/portfolio", response_class=HTMLResponse)
async def portfolio_page(request: Request) -> Response:
    """Ommaviy portfolio sahifasi (login talab qilinmaydi)."""
    return _render(request, "portfolio.html", {})


@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    mode: str = Query(default="login"),
    next: str | None = Query(default=None),
    registered: int = Query(default=0),
) -> Response:
    session = await authenticate(request)
    if session.user is not None:
        return RedirectResponse("/dashboard", status_code=303)

    active_mode = "register" if mode == "register" else "login"
    notice = "Hisob yaratildi. Endi email va parol bilan kiring." if registered == 1 else None
    return _render(
        request,
        "login.html",
        _login_context(active_mode, safe_next_path(next), notice=notice),
    )


@router.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request) -> Response:
    verify_same_origin(request)
    form = await request.form()
    email = str(form.get("email", "")).strip()
    password = str(form.get("password", ""))
    next_path = safe_next_path(str(form.get("next", "")))

    if not email or not password:
        return _render(
            request,
            "login.html",
            _login_context(
                "login",
                next_path,
                error="Email va parolni kiriting.",
                values={"email": email},
            ),
            status_code=400,
        )

    client = get_client(request)
    try:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
    except httpx.HTTPError:
        return _render(
            request,
            "login.html",
            _login_context(
                "login",
                next_path,
                error="Server bilan aloqa yo'q. Keyinroq qayta urinib ko'ring.",
                values={"email": email},
            ),
            status_code=503,
        )

    if response.status_code == 200:
        tokens = response.json()
        redirect = RedirectResponse(next_path, status_code=303)
        set_auth_cookies(redirect, tokens["access_token"], tokens["refresh_token"])
        return redirect

    return _render(
        request,
        "login.html",
        _login_context(
            "login",
            next_path,
            error=error_message(response),
            values={"email": email},
        ),
        status_code=response.status_code if response.status_code < 500 else 502,
    )


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, next: str | None = Query(default=None)) -> Response:
    target = f"/login?mode=register&next={quote(safe_next_path(next), safe='')}"
    return RedirectResponse(target, status_code=303)


@router.post("/register", response_class=HTMLResponse)
async def register_submit(request: Request) -> Response:
    verify_same_origin(request)
    form = await request.form()
    username = str(form.get("username", "")).strip()
    email = str(form.get("email", "")).strip()
    password = str(form.get("password", ""))
    confirm = str(form.get("password_confirm", ""))
    next_path = safe_next_path(str(form.get("next", "")))

    values = {"username": username, "email": email}

    def fail(message: str, status_code: int = 400) -> Response:
        return _render(
            request,
            "login.html",
            _login_context("register", next_path, error=message, values=values),
            status_code=status_code,
        )

    if len(username) < 2:
        return fail("Foydalanuvchi nomi kamida 2 belgidan iborat bo'lishi kerak.")
    if not email:
        return fail("Email kiriting.")
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        return fail(f"Parol kamida {settings.PASSWORD_MIN_LENGTH} belgidan iborat bo'lishi kerak.")
    if len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        return fail(f"Parol {BCRYPT_MAX_BYTES} baytdan oshmasligi kerak.")
    if password != confirm:
        return fail("Parollar mos kelmadi.")

    client = get_client(request)
    try:
        created = await client.post(
            "/api/v1/auth/register",
            json={"username": username, "email": email, "password": password},
        )
    except httpx.HTTPError:
        return fail("Server bilan aloqa yo'q. Keyinroq qayta urinib ko'ring.", 503)

    if created.status_code != 201:
        return fail(error_message(created), 409 if created.status_code == 409 else 422)

    try:
        logged_in = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
    except httpx.HTTPError:
        logged_in = None

    if logged_in is not None and logged_in.status_code == 200:
        tokens = logged_in.json()
        redirect = RedirectResponse(next_path, status_code=303)
        set_auth_cookies(redirect, tokens["access_token"], tokens["refresh_token"])
        return redirect

    return RedirectResponse("/login?registered=1", status_code=303)


@router.post("/logout")
async def logout(request: Request) -> Response:
    verify_same_origin(request)
    response = RedirectResponse("/login", status_code=303)
    clear_auth_cookies(response)
    return response


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    status: str | None = Query(default=None),
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
) -> Response:
    session = await authenticate(request)
    if session.user is None:
        return _expired(request)

    status_filter = status if status in STATUS_META else None
    query = search.strip()[:100]
    offset = (page - 1) * PAGE_SIZE
    params: dict[str, Any] = {"limit": PAGE_SIZE, "offset": offset, "sort": "-id"}
    if status_filter:
        params["status"] = status_filter
    if query:
        params["search"] = query

    client = get_client(request)
    headers = auth_headers(session.access_token)
    try:
        stats_response, tasks_response = await asyncio.gather(
            client.get("/api/v1/tasks/stats", headers=headers),
            client.get("/api/v1/tasks", params=params, headers=headers),
        )
        owners: dict[int, str] = {}
        if session.user["role"] == "admin":
            users_response = await client.get(
                "/api/v1/users",
                params={"limit": 100, "offset": 0},
                headers=headers,
            )
            if users_response.status_code == 200:
                owners = {
                    item["id"]: item["username"] for item in users_response.json().get("items", [])
                }
    except httpx.HTTPError:
        return _page_error(
            request,
            session,
            "Server bilan aloqa yo'q",
            "Ma'lumotlarni yuklab bo'lmadi. Keyinroq qayta urinib ko'ring.",
        )

    if stats_response.status_code == 401 or tasks_response.status_code == 401:
        return _expired(request)
    if stats_response.status_code != 200 or tasks_response.status_code != 200:
        return _page_error(
            request,
            session,
            "Ma'lumot yuklanmadi",
            "Vazifalarni olishda xatolik yuz berdi. Sahifani yangilab ko'ring.",
        )

    stats = stats_response.json()
    data = tasks_response.json()
    total = data.get("total", 0)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    tasks = data.get("items", [])

    context = base_context(session.user, "dashboard", "Boshqaruv")
    context.update(
        stats=stats,
        tasks=tasks,
        total=total,
        page=page,
        pages=pages,
        per_page=PAGE_SIZE,
        status_filter=status_filter,
        search=query,
        owners=owners,
        done_pct=percent(stats["done"], stats["total"]),
        status_pcts={key: percent(stats[key], stats["total"]) for key in STATUS_META},
        first_index=offset + 1 if total else 0,
        last_index=offset + len(tasks),
        is_admin=session.user["role"] == "admin",
    )
    return _render(request, "dashboard.html", context, session)


@router.get("/board", response_class=HTMLResponse)
async def board(
    request: Request,
    search: str = Query(default=""),
) -> Response:
    session = await authenticate(request)
    if session.user is None:
        return _expired(request)

    query = search.strip()[:100]
    params: dict[str, Any] = {"limit": BOARD_LIMIT, "offset": 0, "sort": "-id"}
    if query:
        params["search"] = query

    client = get_client(request)
    headers = auth_headers(session.access_token)
    try:
        tasks_response = await client.get("/api/v1/tasks", params=params, headers=headers)
        owners: dict[int, str] = {}
        if session.user["role"] == "admin":
            users_response = await client.get(
                "/api/v1/users",
                params={"limit": 100, "offset": 0},
                headers=headers,
            )
            if users_response.status_code == 200:
                owners = {
                    item["id"]: item["username"] for item in users_response.json().get("items", [])
                }
    except httpx.HTTPError:
        return _page_error(
            request,
            session,
            "Server bilan aloqa yo'q",
            "Kanban taxtasini yuklab bo'lmadi. Keyinroq qayta urinib ko'ring.",
        )

    if tasks_response.status_code == 401:
        return _expired(request)
    if tasks_response.status_code != 200:
        return _page_error(
            request,
            session,
            "Taxta yuklanmadi",
            "Vazifalarni olishda xatolik yuz berdi. Sahifani yangilab ko'ring.",
        )

    data = tasks_response.json()
    items = data.get("items", [])
    columns = [
        {
            **meta,
            "status": key,
            "tasks": [task for task in items if task["status"] == key],
        }
        for key, meta in STATUS_META.items()
    ]

    context = base_context(session.user, "board", "Kanban")
    context.update(
        columns=columns,
        total=data.get("total", 0),
        shown=len(items),
        search=query,
        owners=owners,
        is_admin=session.user["role"] == "admin",
    )
    return _render(request, "board.html", context, session)


@router.get("/admin/users", response_class=HTMLResponse)
async def admin_users(
    request: Request,
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
) -> Response:
    session = await authenticate(request)
    if session.user is None:
        return _expired(request)

    if session.user["role"] != "admin":
        return _page_error(
            request,
            session,
            "Ruxsat yo'q",
            "Bu sahifa faqat administratorlar uchun. Bosh sahifaga qaytishingiz mumkin.",
            403,
        )

    query = search.strip()[:100]
    offset = (page - 1) * USERS_PAGE_SIZE
    params: dict[str, Any] = {"limit": USERS_PAGE_SIZE, "offset": offset}
    if query:
        params["search"] = query

    client = get_client(request)
    headers = auth_headers(session.access_token)
    try:
        response = await client.get("/api/v1/users", params=params, headers=headers)
    except httpx.HTTPError:
        return _page_error(
            request,
            session,
            "Server bilan aloqa yo'q",
            "Foydalanuvchilarni yuklab bo'lmadi. Keyinroq qayta urinib ko'ring.",
        )

    if response.status_code == 401:
        return _expired(request)
    if response.status_code != 200:
        return _page_error(
            request,
            session,
            "Foydalanuvchilar yuklanmadi",
            "Ro'yxatni olishda xatolik yuz berdi. Sahifani yangilab ko'ring.",
        )

    data = response.json()
    total = data.get("total", 0)

    context = base_context(session.user, "admin", "Foydalanuvchilar")
    context.update(
        users=data.get("items", []),
        total=total,
        page=page,
        pages=max(1, math.ceil(total / USERS_PAGE_SIZE)),
        per_page=USERS_PAGE_SIZE,
        search=query,
        first_index=offset + 1 if total else 0,
        last_index=offset + len(data.get("items", [])),
    )
    return _render(request, "admin.html", context, session)
