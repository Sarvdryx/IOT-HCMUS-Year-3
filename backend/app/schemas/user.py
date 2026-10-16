"""Pydantic v2 schemas for User I/O."""

import re
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,100}$")


def validate_password_strength(v: str) -> str:
    """Shared rule for register / change / reset. Mirrored in the frontend for instant feedback."""
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")  # bcrypt hard limit
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must contain at least one letter and one digit")
    return v


NewPassword = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(validate_password_strength)]


class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=100)
    full_name: str | None = Field(default=None, max_length=255)

    @field_validator("username")
    @classmethod
    def _username_charset(cls, v: str) -> str:
        if not USERNAME_RE.match(v):
            raise ValueError("Username may only contain letters, digits, '_', '.', '-'")
        return v.lower()

    @field_validator("email")
    @classmethod
    def _email_lower(cls, v: str) -> str:
        return v.lower()


class UserCreate(UserBase):
    """Public registration payload. `role` is intentionally NOT accepted here."""

    password: NewPassword


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    email: str  # plain str on output: never fail a response on legacy/odd addresses
    username: str
    full_name: str | None
    role: UserRole
    is_active: bool
    password_changed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    """Fields a user may change on their own account."""

    full_name: str | None = Field(default=None, max_length=255)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: NewPassword


class ResetTokenStatus(BaseModel):
    valid: bool
    email_hint: str | None = None


class UserAdminUpdate(BaseModel):
    """Fields an admin may change on another account."""

    role: UserRole | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)


class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
