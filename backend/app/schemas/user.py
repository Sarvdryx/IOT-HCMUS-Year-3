# Schema tài khoản người dùng và mật khẩu.
import re
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,100}$")


# Kiểm tra độ mạnh mật khẩu, dùng chung cho đăng ký và đổi mật khẩu.
def validate_password_strength(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must contain at least one letter and one digit")
    return v


NewPassword = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(validate_password_strength)]


# Trường chung của người dùng.
class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=100)
    full_name: str | None = Field(default=None, max_length=255)

    # Chỉ cho phép chữ, số và vài ký tự trong username.
    @field_validator("username")
    @classmethod
    def _username_charset(cls, v: str) -> str:
        if not USERNAME_RE.match(v):
            raise ValueError("Username may only contain letters, digits, '_', '.', '-'")
        return v.lower()

    # Đổi email về chữ thường.
    @field_validator("email")
    @classmethod
    def _email_lower(cls, v: str) -> str:
        return v.lower()


# Dữ liệu đăng ký, không nhận trường role.
class UserCreate(UserBase):
    password: NewPassword


# Thông tin người dùng trả về.
class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    uuid: UUID
    email: str
    username: str
    full_name: str | None
    role: UserRole
    is_active: bool
    password_changed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# Các trường người dùng được tự sửa.
class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)


# Dữ liệu đổi mật khẩu.
class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword


# Email yêu cầu đặt lại mật khẩu.
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


# Token và mật khẩu mới.
class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: NewPassword


# Kết quả kiểm tra link đặt lại.
class ResetTokenStatus(BaseModel):
    valid: bool
    email_hint: str | None = None


# Các trường admin được sửa trên tài khoản khác.
class UserAdminUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)


# Danh sách người dùng có phân trang.
class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
