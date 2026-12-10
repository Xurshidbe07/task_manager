"""Jinja2 environment, filters and shared presentation metadata."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Statuslar uchun yorliq va Tailwind klasslari bir joyda.
# Tailwind `content` sozlamasi app/web/**/*.py fayllarini ham skanerlaydi.
STATUS_META: dict[str, dict[str, str]] = {
    "todo": {
        "label": "Rejada",
        "badge": "bg-amber-50 text-amber-700 ring-amber-600/15",
        "dot": "bg-amber-500",
        "soft": "bg-amber-50 text-amber-600",
        "bar": "bg-amber-400",
        "icon": "clock",
    },
    "in_progress": {
        "label": "Jarayonda",
        "badge": "bg-sky-50 text-sky-700 ring-sky-600/15",
        "dot": "bg-sky-500",
        "soft": "bg-sky-50 text-sky-600",
        "bar": "bg-sky-400",
        "icon": "loader",
    },
    "done": {
        "label": "Bajarildi",
        "badge": "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
        "dot": "bg-emerald-500",
        "soft": "bg-emerald-50 text-emerald-600",
        "bar": "bg-emerald-400",
        "icon": "check",
    },
}

ROLE_LABELS = {"user": "Foydalanuvchi", "admin": "Administrator"}
APP_NAME = "TaskFlow UZ"

_AVATAR_CLASSES = (
    "bg-indigo-100 text-indigo-700",
    "bg-rose-100 text-rose-700",
    "bg-amber-100 text-amber-700",
    "bg-emerald-100 text-emerald-700",
    "bg-sky-100 text-sky-700",
    "bg-violet-100 text-violet-700",
)

_WEEKDAYS = (
    "dushanba",
    "seshanba",
    "chorshanba",
    "payshanba",
    "juma",
    "shanba",
    "yakshanba",
)


def _letters(value: str) -> str:
    return "".join(char for char in value if char.isalnum())


def initials(value: str | None) -> str:
    """`Ali Valiyev` -> `AV`, `ali` -> `AL`."""
    parts = [part for part in str(value or "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        letters = _letters(parts[0])
        return (letters[:2] or "?").upper()
    first = _letters(parts[0])
    last = _letters(parts[-1])
    if not first or not last:
        return "?"
    return f"{first[0]}{last[0]}".upper()


def avatar_class(value: int | str | None) -> str:
    try:
        index = int(value or 0)
    except (TypeError, ValueError):
        index = 0
    return _AVATAR_CLASSES[index % len(_AVATAR_CLASSES)]


def format_date(value: str | datetime | None) -> str:
    """ISO sanani `04.12.2026` ko'rinishida qaytaradi."""
    if not value:
        return "—"
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return str(value)
    return parsed.strftime("%d.%m.%Y")


def greeting_for(now: datetime) -> str:
    hour = now.hour
    if hour < 12:
        return "Xayrli tong"
    if hour < 18:
        return "Xayrli kun"
    return "Xayrli kech"


def today_label(now: datetime) -> str:
    return f"{now:%d.%m.%Y}, {_WEEKDAYS[now.weekday()]}"


def percent(part: int, total: int) -> int:
    if not total:
        return 0
    return round(part / total * 100)


templates.env.filters["initials"] = initials
templates.env.filters["avatar_class"] = avatar_class
templates.env.filters["uz_date"] = format_date
templates.env.filters["percent"] = percent

templates.env.globals.update(
    APP_NAME=APP_NAME,
    STATUS_META=STATUS_META,
    ROLE_LABELS=ROLE_LABELS,
)


def base_context(user: dict[str, Any] | None, active_nav: str, page_title: str) -> dict[str, Any]:
    """Har bir sahifa uchun umumiy kontekst."""
    now = datetime.now()
    return {
        "user": user,
        "active_nav": active_nav,
        "page_title": page_title,
        "greeting": greeting_for(now),
        "today": today_label(now),
    }
