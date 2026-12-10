# Endpoint tài khoản: xem, sửa hồ sơ và đổi mật khẩu.
from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from app.api.cookies import token_response
from app.api.deps import CurrentUser, DbSession
from app.crud import user as user_crud
from app.schemas.token import AccessTokenResponse
from app.schemas.user import PasswordChange, UserProfileUpdate, UserRead
from app.services import auth as auth_service
from app.services import email as email_service
from app.services import password as password_service
from app.services.auth import AuthError

router = APIRouter(prefix="/users", tags=["users"])


# Thông tin tài khoản đang đăng nhập.
@router.get("/me", response_model=UserRead)
async def read_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


# Cập nhật hồ sơ của chính mình.
@router.patch("/me", response_model=UserRead)
async def update_me(data: UserProfileUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, (value.strip() or None) if isinstance(value, str) else value)
    return UserRead.model_validate(await user_crud.save(db, user))


# Đổi mật khẩu, đăng xuất các phiên khác và cấp token mới cho phiên này.
@router.post("/me/password", response_model=AccessTokenResponse)
async def change_password(
    data: PasswordChange,
    user: CurrentUser,
    db: DbSession,
    response: Response,
    background: BackgroundTasks,
) -> AccessTokenResponse:
    try:
        user = await password_service.change_password(db, user, data.current_password, data.new_password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    background.add_task(email_service.send_password_changed_email, user.email, user.full_name or user.username)
    return token_response(response, auth_service.issue_tokens(user))
