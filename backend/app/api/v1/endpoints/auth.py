"""/auth — register, login, refresh, logout, forgot / reset password."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Query, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.cookies import clear_refresh_cookie, token_response
from app.api.deps import DbSession, client_ip
from app.core.config import settings
from app.core.rate_limit import SlidingWindowLimiter
from app.schemas.token import AccessTokenResponse, MessageResponse
from app.schemas.user import ForgotPasswordRequest, ResetPasswordRequest, ResetTokenStatus, UserCreate, UserRead
from app.services import auth as auth_service
from app.services import email as email_service
from app.services import password as password_service
from app.services.auth import AuthError

router = APIRouter(prefix="/auth", tags=["auth"])

login_limiter = SlidingWindowLimiter(settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_WINDOW_SECONDS)
forgot_limiter = SlidingWindowLimiter(settings.FORGOT_RATE_LIMIT, 3600)

FORGOT_MESSAGE = "If an account exists for this email, a reset link has been sent."


def _http(exc: AuthError) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return HTTPException(status_code=exc.status_code, detail=exc.detail, headers=headers)


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many attempts, please try again later",
        headers={"Retry-After": str(retry_after)},
    )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: DbSession) -> UserRead:
    try:
        user = await auth_service.register(db, data)
    except AuthError as exc:
        raise _http(exc) from exc
    return UserRead.model_validate(user)


@router.post("/login", response_model=AccessTokenResponse)
async def login(
    request: Request,
    response: Response,
    db: DbSession,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> AccessTokenResponse:
    """OAuth2 password flow. `username` field accepts either username or email."""
    key = f"{client_ip(request)}|{form.username.strip().lower()}"
    if not login_limiter.hit(key):
        raise _too_many(login_limiter.retry_after(key))
    try:
        user = await auth_service.authenticate(db, form.username, form.password)
    except AuthError as exc:
        raise _http(exc) from exc
    login_limiter.reset(key)  # successful login clears the counter
    return token_response(response, auth_service.issue_tokens(user))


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
    return token_response(response, pair)


@router.post("/logout", response_model=MessageResponse)
async def logout(response: Response) -> MessageResponse:
    clear_refresh_cookie(response)
    return MessageResponse(detail="Logged out")


@router.post("/forgot-password", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    data: ForgotPasswordRequest, request: Request, db: DbSession, background: BackgroundTasks
) -> MessageResponse:
    """Always answers the same way so the endpoint can't be used to discover registered e-mails."""
    ip = client_ip(request)
    if not forgot_limiter.hit(ip):
        raise _too_many(forgot_limiter.retry_after(ip))
    mail = await password_service.request_reset(db, data.email, ip)
    if mail is not None:
        background.add_task(email_service.send_password_reset_email, mail.to, mail.name, mail.link)
    return MessageResponse(detail=FORGOT_MESSAGE)


@router.get("/reset-password/verify", response_model=ResetTokenStatus)
async def verify_reset_token(db: DbSession, token: Annotated[str, Query(min_length=20, max_length=200)]) -> ResetTokenStatus:
    """Lets the reset page show 'link expired' up-front instead of after the user typed a password."""
    try:
        hint = await password_service.verify_reset_token(db, token)
    except AuthError as exc:
        raise _http(exc) from exc
    return ResetTokenStatus(valid=True, email_hint=hint)


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    data: ResetPasswordRequest, response: Response, db: DbSession, background: BackgroundTasks
) -> MessageResponse:
    try:
        user = await password_service.reset_password(db, data.token, data.new_password)
    except AuthError as exc:
        raise _http(exc) from exc
    clear_refresh_cookie(response)  # whatever session this browser had is revoked anyway
    background.add_task(email_service.send_password_changed_email, user.email, user.full_name or user.username)
    return MessageResponse(detail="Password has been reset. Please sign in with your new password.")
