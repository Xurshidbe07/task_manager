"""DEV ONLY: drops the initial hand-made tables.

Used exactly once — before the first Alembic migration — so that
migrations become the single source of truth for the schema.
Never run this against data you care about.
"""

import sys
from pathlib import Path

# `python scripts/reset_db.py` ishga tushganda `app` paketini topish uchun.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.eventloop import run as run_async  # noqa: E402
from app.db.session import engine  # noqa: E402


async def main() -> None:
    async with engine.connect() as conn:
        db, user = (await conn.execute(text("select current_database(), current_user"))).one()
        tables = (
            (
                await conn.execute(
                    text(
                        "select table_name from information_schema.tables "
                        "where table_schema = 'public' order by 1"
                    )
                )
            )
            .scalars()
            .all()
        )
        print(f"connected: db={db} user={user}")
        print(f"before:  {tables or '(empty)'}")

    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE IF EXISTS tasks, users CASCADE"))

    async with engine.connect() as conn:
        tables = (
            (
                await conn.execute(
                    text(
                        "select table_name from information_schema.tables "
                        "where table_schema = 'public' order by 1"
                    )
                )
            )
            .scalars()
            .all()
        )
        print(f"after:   {tables or '(empty)'}")

    await engine.dispose()


if __name__ == "__main__":
    run_async(main())
