# Đọc cấu hình backend từ biến môi trường và file .env.
import ssl
from functools import lru_cache
from typing import Annotated, Any, Literal
from urllib.parse import parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from pydantic import Field, SecretStr, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

SslMode = Literal["disable", "require", "verify-full"]


# Toàn bộ cấu hình của backend.
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PROJECT_NAME: str = "Smart Posture & Health Monitoring System"
    ENVIRONMENT: Literal["development", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"
    PUBLIC_APP_URL: str = "http://localhost"
    WIFI_LOG_PORT: int = Field(default=4210, ge=1, le=65535)
    ESP32_API_PASSWORD: SecretStr | None = None
    EDGE_TOKEN: str | None = None
    APP_TIMEZONE: str = "Asia/Ho_Chi_Minh"
    TELEGRAM_BOT_TOKEN: str | None = None
    BACKEND_CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    DATABASE_URL: str | None = None
    POSTGRES_USER: str = "posture"
    POSTGRES_PASSWORD: str = "posture"
    POSTGRES_DB: str = "posture"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DB_SSL_MODE: SslMode = "disable"
    DB_SSL_ROOT_CERT: str | None = None
    DB_USE_PGBOUNCER: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_CONNECT_TIMEOUT: int = 10

    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    REFRESH_COOKIE_NAME: str = "refresh_token"
    COOKIE_SECURE: bool = False

    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    PASSWORD_RESET_MAX_PER_HOUR: int = 3

    LOGIN_RATE_LIMIT: int = 10
    LOGIN_RATE_WINDOW_SECONDS: int = 300
    FORGOT_RATE_LIMIT: int = 5

    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "PostureAI <no-reply@example.com>"
    SMTP_STARTTLS: bool = True
    SMTP_SSL: bool = False

    NTFY_SERVER: str = "https://ntfy.sh"
    NTFY_TOKEN: str | None = None

    MQTT_HOST: str | None = None
    MQTT_PORT: int = Field(default=1883, ge=1, le=65535)
    MQTT_USER: str | None = None
    MQTT_PASSWORD: str | None = None
    MQTT_TLS: bool = False
    MQTT_TOPIC_PREFIX: str = Field(default="postureai", pattern=r"^[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*$")
    # Địa chỉ broker hiển thị cho điện thoại; để trống thì tự lấy IP LAN của máy khi broker chạy cùng máy.
    MQTT_PUBLIC_HOST: str | None = None

    FIRST_ADMIN_EMAIL: str | None = None
    FIRST_ADMIN_USERNAME: str = "admin"
    FIRST_ADMIN_PASSWORD: str | None = None

    # Tách chuỗi CORS origins thành danh sách.
    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # Đổi chuỗi rỗng thành None.
    @field_validator(
        "DATABASE_URL", "SMTP_HOST", "DB_SSL_ROOT_CERT", "FIRST_ADMIN_EMAIL",
        "NTFY_TOKEN", "MQTT_HOST", "MQTT_USER", "MQTT_PASSWORD", "MQTT_PUBLIC_HOST", mode="before",
    )
    @classmethod
    def _empty_to_none(cls, v: Any) -> Any:
        return None if isinstance(v, str) and not v.strip() else v

    # Bỏ dấu gạch chéo cuối URL.
    @field_validator("PUBLIC_APP_URL", "NTFY_SERVER")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

    # Chặn chạy production với secret mẫu.
    @model_validator(mode="after")
    def _reject_placeholder_secrets(self) -> "Settings":
        if self.ENVIRONMENT == "production":
            placeholders = [
                self.JWT_SECRET_KEY.startswith("replace-with"),
                self.POSTGRES_PASSWORD.startswith("change-me") and not self.DATABASE_URL,
                bool(self.DATABASE_URL and "change-me" in self.DATABASE_URL),
                (self.FIRST_ADMIN_PASSWORD or "") == "ChangeMe123!",
            ]
            if any(placeholders):
                raise ValueError("Placeholder secrets detected in .env — set real values before running in production")
        return self

    # Chuỗi kết nối database cho SQLAlchemy.
    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        if self.DATABASE_URL:
            parts = urlsplit(self.DATABASE_URL)
            scheme = "postgresql+asyncpg"
            query = [(k, v) for k, v in parse_qsl(parts.query) if k not in {"sslmode", "ssl", "pgbouncer", "channel_binding"}]
            url = urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), ""))
        else:
            url = (
                f"postgresql+asyncpg://{quote_plus(self.POSTGRES_USER)}:{quote_plus(self.POSTGRES_PASSWORD)}"
                f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
            )
        if self.use_pgbouncer:
            url += ("&" if "?" in url else "?") + "prepared_statement_cache_size=0"
        return url

    # Có đang kết nối qua PgBouncer không.
    @property
    def use_pgbouncer(self) -> bool:
        if self.DB_USE_PGBOUNCER:
            return True
        if self.DATABASE_URL:
            q = dict(parse_qsl(urlsplit(self.DATABASE_URL).query))
            return q.get("pgbouncer", "").lower() == "true"
        return False

    # Chế độ SSL thực tế, ưu tiên giá trị trong DATABASE_URL.
    @property
    def effective_ssl_mode(self) -> SslMode:
        if self.DATABASE_URL:
            q = dict(parse_qsl(urlsplit(self.DATABASE_URL).query))
            mode = q.get("sslmode")
            if mode in {"require", "prefer", "allow"}:
                return "require"
            if mode in {"verify-ca", "verify-full"}:
                return "verify-full"
            if mode == "disable":
                return "disable"
        return self.DB_SSL_MODE

    # Tham số kết nối asyncpg theo chế độ SSL và PgBouncer.
    def db_connect_args(self) -> dict[str, Any]:
        args: dict[str, Any] = {"timeout": self.DB_CONNECT_TIMEOUT}
        mode = self.effective_ssl_mode
        if mode == "require":
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            args["ssl"] = ctx
        elif mode == "verify-full":
            args["ssl"] = ssl.create_default_context(cafile=self.DB_SSL_ROOT_CERT)
        if self.use_pgbouncer:
            args["statement_cache_size"] = 0
            args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4().hex}__"
        return args

    # Đã cấu hình SMTP để gửi email chưa.
    @property
    def smtp_enabled(self) -> bool:
        return bool(self.SMTP_HOST)

    # Đã cấu hình MQTT broker chưa.
    @property
    def mqtt_enabled(self) -> bool:
        return bool(self.MQTT_HOST)


# Trả về đối tượng cấu hình dùng chung.
@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
