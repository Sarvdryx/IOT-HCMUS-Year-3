"""Import every model here so Alembic's autogenerate sees the full metadata."""

from app.db.base import Base
from app.models.user import User, UserRole

__all__ = ["Base", "User", "UserRole"]
