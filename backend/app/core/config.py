from functools import lru_cache
from typing import Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SESSION_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/physio_ai"
    session_secret: str = DEV_SESSION_SECRET
    public_app_url: str = "http://localhost:3000"
    audio_auto_delete: bool = True
    allowed_origins: str = "http://localhost:3000"
    environment: str = "dev"

    hy_llm_base_url: str = "https://hy-llm.bioturing.com/v1"
    hy_llm_api_key: str | None = None
    hy_llm_stt_model: str = ""
    hy_llm_chat_model: str = ""
    hy_llm_force_mock: bool = False

    storage_driver: str = "minio"
    s3_endpoint: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket: str = "physio-ai"

    @field_validator("environment")
    @classmethod
    def _normalize_environment(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("hy_llm_api_key")
    @classmethod
    def _blank_api_key_is_absent(cls, value: str | None) -> str | None:
        # `.env.example` ships `HY_LLM_API_KEY=` — an empty value must mean
        # "no key" (mock mode), not a key of "" sent to the gateway.
        if value is None or not value.strip():
            return None
        return value.strip()

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def _reject_insecure_secret_in_production(self) -> Self:
        if self.is_production and (
            not self.session_secret.strip() or self.session_secret == DEV_SESSION_SECRET
        ):
            raise ValueError(
                "SESSION_SECRET must be set to a real secret when ENVIRONMENT=production"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
