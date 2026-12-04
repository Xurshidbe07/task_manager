"""Event-loop compatibility for async database drivers.

On Windows the default ``ProactorEventLoop`` cannot run psycopg's async
connections:

    psycopg.InterfaceError: Psycopg cannot use the 'ProactorEventLoop'
    to run in async mode.

``SelectorEventLoop`` supports them, so uvicorn / alembic / helper scripts
build that loop explicitly on Windows. On other platforms nothing changes.
"""

import asyncio
import sys
from collections.abc import Coroutine
from typing import Any, TypeVar

T = TypeVar("T")


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Loop factory for uvicorn: ``loop="app.core.eventloop:selector_loop_factory"``."""
    return asyncio.SelectorEventLoop()


def run(coro: Coroutine[Any, Any, T]) -> T:
    """``asyncio.run`` with a loop that psycopg can use on Windows."""
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    return asyncio.run(coro, loop_factory=loop_factory)
