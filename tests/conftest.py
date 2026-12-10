"""Umumiy pytest fixture'lari: izolyatsiyalangan test bazasi va API klient.

Testlar alohida `task_manager_test` bazasida ishlaydi. Baza mavjud bo'lmasa,
lokal muhitda avtomatik yaratiladi. Har bir test oldidan va oxiridan jadvallar
`TRUNCATE` qilinadi, shuning uchun testlar bir-biriga ta'sir qilmaydi.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

os.environ.setdefault("SECRET_KEY", "pytest-only-secret-key-at-least-32-characters")


def pytest_asyncio_loop_factories():
    """Har bir test uchun event loop yaratish usulini belgilaydi.

    Windows'da psycopg async ulanishi ProactorEventLoop'da ishlamaydi,
    shuning uchun SelectorEventLoop ishlatamiz. Boshqa tizimlarda esa
    standart `asyncio.new_event_loop` qoladi.
    """
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return {"default": asyncio.new_event_loop}


from app.core.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.enums import Role  # noqa: E402
from app.models.user import User  # noqa: E402
from tests.helpers import TEST_PASSWORD_HASH  # noqa: E402


def _test_database_url() -> URL:
    configured = os.getenv("TEST_DATABASE_URL")
    if configured:
        return make_url(configured)
    return make_url(settings.DATABASE_URL).set(database="task_manager_test")


TEST_DATABASE_URL = _test_database_url()


def _prepare_database() -> None:
    """Test bazasini yaratadi va jadvallarni toza holatda qayta quradi."""
    database = TEST_DATABASE_URL.database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise RuntimeError("TEST_DATABASE_URL dagi baza nomi noto'g'ri")

    maintenance = create_engine(
        TEST_DATABASE_URL.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    try:
        with maintenance.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": database},
            ).scalar()
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{database}"'))
    finally:
        maintenance.dispose()

    engine = create_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()


def _drop_tables() -> None:
    engine = create_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        Base.metadata.drop_all(engine)
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def database() -> Iterator[None]:
    try:
        _prepare_database()
    except SQLAlchemyError as exc:
        if os.getenv("CI"):
            raise
        pytest.skip(f"PostgreSQL test bazasi mavjud emas: {exc}")

    yield

    with contextlib.suppress(SQLAlchemyError):
        _drop_tables()


@pytest.fixture
async def engine(database: None) -> AsyncIterator[AsyncEngine]:
    """Test uchun async engine. `NullPool` — har bir sessiya yangi ulanish oladi."""
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


async def _truncate(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE tasks, users RESTART IDENTITY CASCADE"))


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Toza baza va sessiya yaratuvchisi.

    Web sahifalar `asyncio.gather` bilan bir nechta API so'rovini parallel
    yuboradi, shuning uchun har bir sessiya o'z ulanishini olishi shart.
    Testlar orasidagi izolyatsiyani `TRUNCATE` ta'minlaydi.
    """
    await _truncate(engine)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await _truncate(engine)


@pytest.fixture
async def client(session_factory) -> AsyncIterator[httpx.AsyncClient]:
    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as http:
            yield http
    finally:
        app.dependency_overrides.pop(get_db, None)


UserFactory = Callable[..., Awaitable[User]]


@pytest.fixture
def user_factory(session_factory) -> UserFactory:
    async def create(
        *,
        email: str | None = None,
        username: str | None = None,
        role: Role = Role.USER,
        is_active: bool = True,
        password_hash: str = TEST_PASSWORD_HASH,
    ) -> User:
        suffix = uuid4().hex[:8]
        user = User(
            username=username or f"Test User {suffix}",
            email=email or f"user-{suffix}@example.com",
            password=password_hash,
            role=role,
            is_active=is_active,
        )
        async with session_factory() as db:
            db.add(user)
            await db.commit()
            await db.refresh(user)
        return user

    return create
