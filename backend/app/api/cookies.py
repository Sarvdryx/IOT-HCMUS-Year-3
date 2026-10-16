"""Refresh-token cookie helpers shared by /auth and /users routes."""

from fastapi import Response

from app.core.config import settings
from app.schemas.token import AccessTokenResponse
from app.schemas.user import UserRead
from app.services.auth import TokenPair

COOKIE_PATH = f"{settings.API_V1_PREFIX}/auth"


def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
        httponly=True,  # invisible to JavaScript -> immune to XSS token theft
        secure=settings.COOKIE_SECURE,
        samesite="strict",  # not sent on cross-site requests -> CSRF protection
        path=COOKIE_PATH,  # only sent to /auth/* endpoints
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )


def token_response(response: Response, pair: TokenPair) -> AccessTokenResponse:
    set_refresh_cookie(response, pair.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return AccessTokenResponse(
        access_token=pair.access_token,
        expires_in=pair.expires_in,
        user=UserRead.model_validate(pair.user),
    )
