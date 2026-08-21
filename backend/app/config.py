import os
from functools import lru_cache
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Recoverly"
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    debug: bool = Field(default=True, validation_alias="DEBUG")

    database_url: str = Field(
        default="sqlite:///./recoverly.db",
        validation_alias="DATABASE_URL"
    )

    # Groq API (OpenAI-compatible, free tier available)
    groq_api_key: Optional[str] = Field(
        default=None,
        validation_alias="GROQ_API_KEY"
    )
    groq_model: str = Field(
        default="llama-3.1-70b-versatile",
        validation_alias="GROQ_MODEL"
    )
    groq_base_url: str = Field(
        default="https://api.groq.com/openai/v1",
        validation_alias="GROQ_BASE_URL"
    )
    groq_timeout_seconds: int = Field(
        default=30,
        validation_alias="GROQ_TIMEOUT_SECONDS"
    )
    groq_max_retries: int = Field(
        default=2,
        validation_alias="GROQ_MAX_RETRIES"
    )

    # Alternative: Gemini API (free tier available)
    gemini_api_key: Optional[str] = Field(
        default=None,
        validation_alias="GEMINI_API_KEY"
    )
    gemini_model: str = Field(
        default="gemini-1.5-flash",
        validation_alias="GEMINI_MODEL"
    )
    gemini_timeout_seconds: int = Field(
        default=30,
        validation_alias="GEMINI_TIMEOUT_SECONDS"
    )
    gemini_max_retries: int = Field(
        default=2,
        validation_alias="GEMINI_MAX_RETRIES"
    )

    # AI Provider selection: "groq", "gemini", or "mock"
    ai_provider: str = Field(
        default="mock",
        validation_alias="AI_PROVIDER"
    )
    ai_mode: str = Field(
        default="mock",
        validation_alias="AI_MODE"
    )

    concurrency_limit: int = Field(
        default=10,
        validation_alias="CONCURRENCY_LIMIT"
    )
    batch_size: int = Field(
        default=50,
        validation_alias="BATCH_SIZE"
    )

    log_level: str = Field(
        default="INFO",
        validation_alias="LOG_LEVEL"
    )
    log_format: str = Field(
        default="json",
        validation_alias="LOG_FORMAT"
    )

    dataset_seed: int = Field(
        default=42,
        validation_alias="DATASET_SEED"
    )
    dataset_size: int = Field(
        default=300,
        validation_alias="DATASET_SIZE"
    )

    quorum_required_votes: int = Field(
        default=2,
        validation_alias="QUORUM_REQUIRED_VOTES"
    )
    quorum_total_verifiers: int = Field(
        default=3,
        validation_alias="QUORUM_TOTAL_VERIFIERS"
    )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()