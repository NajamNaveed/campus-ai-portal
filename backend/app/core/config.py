"""Central settings, read from environment variables (never hardcode secrets)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    secret_key: str
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    llm_provider: str = "gemini"


settings = Settings()  # type: ignore[call-arg]
