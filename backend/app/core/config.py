from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def with_driver(url: str) -> str:
    """Hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver named."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings(BaseSettings):
    """Read from environment variables; .env is used when running outside Docker."""

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_env: str = "development"
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    log_level: str = "INFO"

    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    cookie_secure: bool = True

    app_url: str = "http://localhost:5173"  # used to build links in emails
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False
    llm_provider: str = "gemini"  # "gemini" or "none"
    gemini_api_key: str = ""  # empty: interviews use the built-in question bank
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: float = 20

    stt_provider: str = "groq"  # "groq" (any OpenAI-compatible endpoint) or "none"
    groq_api_key: str = ""
    stt_model: str = "whisper-large-v3"
    stt_base_url: str = "https://api.groq.com/openai/v1"

    storage_backend: str = "local"  # "local" or "s3"
    storage_dir: str = "var/audio"
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "auto"

    email_provider: str = "smtp"  # "smtp", or "brevo" (HTTPS, for hosts that block SMTP ports)
    brevo_api_key: str = ""
    # Proxies in front of the API that append to X-Forwarded-For. 0 = use the connecting address.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    mail_from: str = "InterviewMate AI <no-reply@interviewmate.local>"

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        return with_driver(url)

    @model_validator(mode="after")
    def safe_for_production(self):
        if self.app_env == "production" and (self.jwt_secret.startswith("change-me") or not self.cookie_secure):
            raise ValueError("Production needs a real JWT_SECRET and COOKIE_SECURE=true")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
