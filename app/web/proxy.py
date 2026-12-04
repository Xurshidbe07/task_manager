"""Thin JSON proxy for browser-side actions.

Brauzer tokenlarni ko'rmaydi; bu endpointlar cookie sessiyasini API'ga uzatadi.
Faqat kerakli maydonlar forward qilinadi.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.web.client import (
    WebSession,
    auth_headers,
    authenticate,
    get_client,
    set_access_cookie,
    verify_same_origin,
)

router = APIRouter(prefix="/web/api", include_in_schema=False)

_TASK_QUERY = {"status", "search", "owner_id", "sort", "limit", "offset"}
_TASK_CREATE_FIELDS = {"title", "description", "status"}
_TASK_UPDATE_FIELDS = {"title", "description", "status"}


async def _require_session(request: Request) -> WebSession:
    verify_same_origin(request)
    session = await authenticate(request)
    if session.user is None:
        raise HTTPException(status_code=401, detail="Avtorizatsiya kerak")
    return session


def _proxy_response(upstream: httpx.Response, session: WebSession) -> Response:
    if upstream.status_code == 204:
        response: Response = Response(status_code=204)
    else:
        try:
            payload = upstream.json()
        except ValueError:
            payload = {"detail": "Server xatosi. Keyinroq qayta urinib ko'ring."}
        response = JSONResponse(payload, status_code=upstream.status_code)

    if session.refreshed_access:
        set_access_cookie(response, session.refreshed_access)
    return response


async def _json_object(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="JSON noto'g'ri yuborilgan") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="JSON obyekt bo'lishi kerak")
    return payload


def _pick(payload: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    cleaned = {key: value for key, value in payload.items() if key in allowed}
    if not cleaned:
        raise HTTPException(status_code=400, detail="O'zgartirish uchun maydon yo'q")
    return cleaned


@router.get("/tasks")
async def list_tasks(request: Request) -> Response:
    session = await _require_session(request)
    params = {key: value for key, value in request.query_params.items() if key in _TASK_QUERY}
    try:
        upstream = await get_client(request).get(
            "/api/v1/tasks",
            params=params,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.post("/tasks")
async def create_task(request: Request) -> Response:
    session = await _require_session(request)
    payload = _pick(await _json_object(request), _TASK_CREATE_FIELDS)
    try:
        upstream = await get_client(request).post(
            "/api/v1/tasks",
            json=payload,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.patch("/tasks/{task_id}")
async def update_task(task_id: int, request: Request) -> Response:
    session = await _require_session(request)
    payload = _pick(await _json_object(request), _TASK_UPDATE_FIELDS)
    try:
        upstream = await get_client(request).patch(
            f"/api/v1/tasks/{task_id}",
            json=payload,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: int, request: Request) -> Response:
    session = await _require_session(request)
    try:
        upstream = await get_client(request).delete(
            f"/api/v1/tasks/{task_id}",
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.get("/users")
async def list_users(request: Request) -> Response:
    session = await _require_session(request)
    allowed = {"search", "limit", "offset"}
    params = {key: value for key, value in request.query_params.items() if key in allowed}
    try:
        upstream = await get_client(request).get(
            "/api/v1/users",
            params=params,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.patch("/users/{user_id}/role")
async def update_user_role(user_id: int, request: Request) -> Response:
    session = await _require_session(request)
    payload = _pick(await _json_object(request), {"role"})
    try:
        upstream = await get_client(request).patch(
            f"/api/v1/users/{user_id}/role",
            json=payload,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.patch("/users/{user_id}/status")
async def update_user_status(user_id: int, request: Request) -> Response:
    session = await _require_session(request)
    payload = _pick(await _json_object(request), {"is_active"})
    try:
        upstream = await get_client(request).patch(
            f"/api/v1/users/{user_id}/status",
            json=payload,
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)


@router.delete("/users/{user_id}")
async def delete_user(user_id: int, request: Request) -> Response:
    session = await _require_session(request)
    try:
        upstream = await get_client(request).delete(
            f"/api/v1/users/{user_id}",
            headers=auth_headers(session.access_token),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="API bilan aloqa yo'q") from exc
    return _proxy_response(upstream, session)
