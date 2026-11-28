"""Application settings loaded from environment variables (12-factor style)."""

import ssl
from functools import lru_cache
from typing import Annotated, Any, Literal
from urllib.parse import parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from pydantic import Field, SecretStr, computed_field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

SslMode = Literal["disable", "require", "verify-full"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    PROJECT_NAME: str = "Smart Posture & Health Monitoring System"
    ENVIRONMENT: Literal["development", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"
    # Public URL of the web app, used to build links in e-mails (password reset...).
    PUBLIC_APP_URL: str = "http://localhost"
    WIFI_LOG_PORT: int = Field(default=4210, ge=1, le=65535)
    ESP32_API_PASSWORD: SecretStr | None = None
    # Shared secret of the edge AI worker (POST /edge/state). Empty = endpoint disabled.
    EDGE_TOKEN: str | None = None
    # Day boundaries for the dashboard / history (PostgreSQL time zone name).
    APP_TIMEZONE: str = "Asia/Ho_Chi_Minh"
    # Emergency (SOS) notifications via a Telegram bot (@BotFather). Empty = Telegram disabled.
    TELEGRAM_BOT_TOKEN: str | None = None
    # Comma-separated list in env, e.g. "http://localhost:5173,https://posture.example.com"
    BACKEND_CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # --- Database (hosted separately: own VPS, Supabase, Neon, RDS...) ---
    # Option A: one full URL (takes precedence), e.g. the connection string your provider gives you:
    #   postgresql://user:pass@db.example.com:5432/posture?sslmode=require
    DATABASE_URL: str | None = None
    # Option B: individual parts.
    POSTGRES_USER: str = "posture"
    POSTGRES_PASSWORD: str = "posture"
    POSTGRES_DB: str = "posture"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    # disable      -> plain TCP (only on a private network / same machine)
    # require      -> encrypted, server certificate not verified (Supabase/Neon default)
    # verify-full  -> encrypted + certificate & hostname verified (set DB_SSL_ROOT_CERT if needed)
    DB_SSL_MODE: SslMode = "disable"
    DB_SSL_ROOT_CERT: str | None = None
    # Set true when connecting through PgBouncer in *transaction* mode (e.g. Supabase port 6543).
    DB_USE_PGBOUNCER: bool = False
    # Managed databases cap connections; keep the pool small (per uvicorn worker!).
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_CONNECT_TIMEOUT: int = 10

    # --- Security / JWT ---
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Refresh token is delivered as an HttpOnly cookie (never readable from JS).
    REFRESH_COOKIE_NAME: str = "refresh_token"
    # Set to true once the VPS is served over HTTPS.
    COOKIE_SECURE: bool = False

    # --- Password reset ---
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    PASSWORD_RESET_MAX_PER_HOUR: int = 3  # per account

    # --- Rate limiting (in-memory, per worker process) ---
    LOGIN_RATE_LIMIT: int = 10  # attempts ...
    LOGIN_RATE_WINDOW_SECONDS: int = 300  # ... per window, per IP + identifier
    FORGOT_RATE_LIMIT: int = 5  # requests per hour per IP

    # --- E-mail (SMTP). Leave SMTP_HOST empty in dev: reset links are printed to the backend log. ---
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "PostureAI <no-reply@example.com>"
    SMTP_STARTTLS: bool = True  # port 587
    SMTP_SSL: bool = False  # port 465

    # --- Bootstrap admin (created on startup if no user with this email exists) ---
    FIRST_ADMIN_EMAIL: str | None = None
    FIRST_ADMIN_USERNAME: str = "admin"
    FIRST_ADMIN_PASSWORD: str | None = None

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("DATABASE_URL", "SMTP_HOST", "DB_SSL_ROOT_CERT", "FIRST_ADMIN_EMAIL", mode="before")
    @classmethod
    def _empty_to_none(cls, v: Any) -> Any:
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("PUBLIC_APP_URL")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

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

    # ---------- Derived database settings ----------
    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        if self.DATABASE_URL:
            parts = urlsplit(self.DATABASE_URL)
            scheme = "postgresql+asyncpg"
            # asyncpg rejects libpq-only params such as sslmode -> handled via DB_SSL_MODE instead.
            query = [(k, v) for k, v in parse_qsl(parts.query) if k not in {"sslmode", "ssl", "pgbouncer"}]
            url = urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), ""))
        else:
            url = (
                f"postgresql+asyncpg://{quote_plus(self.POSTGRES_USER)}:{quote_plus(self.POSTGRES_PASSWORD)}"
                f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
            )
        if self.use_pgbouncer:
            url += ("&" if "?" in url else "?") + "prepared_statement_cache_size=0"
        return url

    @property
    def use_pgbouncer(self) -> bool:
        if self.DB_USE_PGBOUNCER:
            return True
        if self.DATABASE_URL:
            q = dict(parse_qsl(urlsplit(self.DATABASE_URL).query))
            return q.get("pgbouncer", "").lower() == "true"
        return False

    @property
    def effective_ssl_mode(self) -> SslMode:
        """sslmode from DATABASE_URL wins if present (so a pasted provider URL just works)."""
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
            # PgBouncer (transaction mode) can't keep server-side prepared statements.
            args["statement_cache_size"] = 0
            args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4().hex}__"
        return args

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.SMTP_HOST)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
