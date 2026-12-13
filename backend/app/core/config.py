from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ai-funnel"
    app_env: str = "dev"
    # Postgres: локальный контейнер `db` из compose.yaml (внешний хостинг больше не используется).
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/app"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:3000",
    ]

    # feature flags: stub vs real implementations
    diagnostic_agent_impl: str = "stub"  # stub | llm
    llm_provider: str = "gigachat"  # gigachat | yandexgpt
    matching_engine_impl: str = "stub"
    # LLM-извлечение фактов лида (системы/отрасль/срок) выключено по умолчанию:
    # без `giga_api_key` движок остаётся полностью детерминированным на правилах.
    matching_llm_extract: bool = False
    # Батчевый пересказ rationale из уже вычисленных фактов; по умолчанию выключен.
    # Без `giga_api_key` используются шаблоны, счёт и ранги не меняются никогда.
    matching_llm_explain: bool = False
    reputation_impl: str = "stub"
    roadmap_impl: str = "stub"
    learning_impl: str = "stub"

    # LLM provider credentials (optional; only used by the "real" adapters)
    gigachat_api_url: str | None = None
    gigachat_api_key: str | None = None
    yandexgpt_api_url: str | None = None
    yandexgpt_api_key: str | None = None

    # Polza.ai (OpenAI-compatible gateway) — суммаризация ТЗ и подбор ИИ-технологий.
    # Без ключа запросы не уходят, диагностика остаётся на детерминированной схеме.
    giga_api_key: str | None = None
    giga_api_url: str = "https://polza.ai/api/v1"
    giga_model: str = "sber/gigachat-4-37b-a3"

    @field_validator("database_url", mode="before")
    @classmethod
    def _ensure_asyncpg_driver(cls, value: object) -> object:
        """Force the asyncpg driver so SQLAlchemy never falls back to psycopg2."""
        if isinstance(value, str):
            url = value.strip()
            if url.startswith("postgres://"):
                return "postgresql+asyncpg://" + url[len("postgres://") :]
            if url.startswith("postgresql://"):
                return "postgresql+asyncpg://" + url[len("postgresql://") :]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
