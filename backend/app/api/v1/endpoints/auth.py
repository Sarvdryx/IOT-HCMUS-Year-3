"""/auth — register, login, refresh, logout."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import DbSession
from app.core.config import settings
from app.schemas.token import AccessTokenResponse, MessageResponse
from app.schemas.user import UserCreate, UserRead
from app.services import auth as auth_service
from app.services.auth import AuthError, TokenPair

router = APIRouter(prefix="/auth", tags=["auth"])

_COOKIE_PATH = f"{settings.API_V1_PREFIX}/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600,
        httponly=True,  # invisible to JavaScript -> immune to XSS token theft
        secure=settings.COOKIE_SECURE,
        samesite="strict",  # not sent on cross-site requests -> CSRF protection
        path=_COOKIE_PATH,  # only sent to /auth/* endpoints
    )


def _token_response(response: Response, pair: TokenPair) -> AccessTokenResponse:
    _set_refresh_cookie(response, pair.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return AccessTokenResponse(
        access_token=pair.access_token,
        expires_in=pair.expires_in,
        user=UserRead.model_validate(pair.user),
    )


def _http(exc: AuthError) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return HTTPException(status_code=exc.status_code, detail=exc.detail, headers=headers)


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: DbSession) -> UserRead:
    try:
        user = await auth_service.register(db, data)
    except AuthError as exc:
        raise _http(exc) from exc
    return UserRead.model_validate(user)


@router.post("/login", response_model=AccessTokenResponse)
async def login(
    response: Response,
    db: DbSession,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> AccessTokenResponse:
    """OAuth2 password flow. `username` field accepts either username or email."""
    try:
        user = await auth_service.authenticate(db, form.username, form.password)
    except AuthError as exc:
        raise _http(exc) from exc
    return _token_response(response, auth_service.issue_tokens(user))


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    response: Response,
    db: DbSession,
    refresh_token: Annotated[str | None, Cookie(alias=settings.REFRESH_COOKIE_NAME)] = None,
) -> AccessTokenResponse:
    """Exchange the HttpOnly refresh cookie for a new access token (and rotate the cookie)."""
    try:
        pair = await auth_service.refresh(db, refresh_token)
    except AuthError as exc:
        raise _http(exc) from exc
    return _token_response(response, pair)


@router.post("/logout", response_model=MessageResponse)
async def logout(response: Response) -> MessageResponse:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=_COOKIE_PATH,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )
    return MessageResponse(detail="Logged out")
