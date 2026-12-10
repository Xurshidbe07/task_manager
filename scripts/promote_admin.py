"""Foydalanuvchini admin qilish.

    python -m scripts.promote_admin ali@example.com

Skript `DATABASE_URL` dagi bazaga ulanadi. Render'dagi bazani lokal
kompyuterdan o'zgartirish uchun Render -> taskflow-db -> External Database
URL'ni `DATABASE_URL` ga qo'ying.
"""

import sys

from sqlalchemy import select

from app.core.eventloop import run
from app.db.session import AsyncSessionLocal
from app.models.enums import Role
from app.models.user import User


async def promote(email: str) -> int:
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            print(f"Foydalanuvchi topilmadi: {email}")
            return 1

        user.role = Role.ADMIN
        await db.commit()
        print(f"{email} endi admin (id={user.id})")
        return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Foydalanish: python -m scripts.promote_admin email@example.com")
        sys.exit(2)
    sys.exit(run(promote(sys.argv[1])))
