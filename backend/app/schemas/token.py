"""Auth token schemas."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.user import UserRead


class AccessTokenResponse(BaseModel):
    """Returned by /auth/login and /auth/refresh.

    The refresh token is NOT in the body — it is set as an HttpOnly cookie.
    """

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # seconds
    user: UserRead


class MessageResponse(BaseModel):
    detail: str
