"""Declarative base for all ORM models.

Models are imported by Alembic (via `app.models`) so that
`Base.metadata` sees every table before autogenerate runs.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared metadata container for SQLAlchemy 2.0 models."""
