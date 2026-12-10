# Schema phản hồi token.
from typing import Literal

from pydantic import BaseModel

from app.schemas.user import UserRead


# Access token trả về khi đăng nhập hoặc làm mới.
class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserRead


# Phản hồi chỉ có một thông báo.
class MessageResponse(BaseModel):
    detail: str
