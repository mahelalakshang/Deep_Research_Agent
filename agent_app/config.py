from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str
    openai_model: str = "gpt-5-mini"
    agent_system_prompt: str = "You are a deep research assistant. Produce structured, detailed reports with citations."
    ddg_max_results: int = 6
    http_timeout_seconds: float = 12.0
    overall_timeout_seconds: float = 180.0
    fetch_top_k_per_angle: int = 3


settings = Settings()  # type: ignore[call-arg]
