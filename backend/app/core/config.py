from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    app_name: str = "GST Autopilot"
    secret_key: str = Field(min_length=32)
    encryption_key: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    database_url: str
    redis_url: str | None = None
    cors_origins: str = "http://localhost:3000"
    cookie_secure: bool = False
    expose_dev_tokens: bool = False
    storage_backend: str = "local"
    storage_local_path: str = "./var/storage"
    s3_endpoint: str | None = None
    s3_bucket: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "GST Autopilot <noreply@localhost>"
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None
    upload_max_bytes: int = 10 * 1024 * 1024

    @field_validator("app_env")
    @classmethod
    def env_name(cls, value: str) -> str:
        allowed = {"development", "test", "production"}
        if value not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}")
        return value

    def model_post_init(self, __context: object) -> None:
        if self.app_env != "production":
            return
        if self.expose_dev_tokens:
            raise ValueError("EXPOSE_DEV_TOKENS must be false in production")
        if not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true in production")
        if self.secret_key.startswith("change-me"):
            raise ValueError("SECRET_KEY is still the sample value")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def dev_tokens_enabled(self) -> bool:
        return self.expose_dev_tokens and self.app_env in {"development", "test"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
