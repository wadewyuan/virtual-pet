from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMConfig(BaseSettings):
    """LLM server configuration sourced from environment variables."""

    model_config = SettingsConfigDict(env_prefix="")

    base_url: str = "http://localhost:8080/v1/"
    """OpenAI-compatible API base URL."""

    model: str = "Gemma-4-E2B"
    """Model identifier passed to the completions endpoint."""

    max_tokens: int = 1024
    """Maximum tokens to generate per completion request."""
