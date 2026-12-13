# Nạp mọi model để Alembic thấy đủ bảng.
from app.db.base import Base
from app.models.monitoring import Alert, Device, FocusSession, MonitorSettings, PostureReading
from app.models.password_reset import PasswordResetToken
from app.models.user import User, UserRole

__all__ = ["Alert", "Base", "Device", "MonitorSettings", "PasswordResetToken", "PostureReading", "User", "UserRole"]
