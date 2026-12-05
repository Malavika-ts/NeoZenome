from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "info"

    # Same shared Postgres instance every other AI-RxOS service uses.
    # Wiki data lives in its own `llm_wiki` schema (see migrations/), not a
    # separate database, so no new datastore is introduced.
    database_url: str = "postgresql://ai_rxos:changeme@postgres:5432/ai_rxos"

    # Unset keys allow only local/test development; production startup requires
    # a nonempty key with sufficient entropy.
    llm_wiki_api_key: str | None = None

    # /llmwiki/query result size (see services/search's LLMWikiProvider).
    query_default_limit: int = 10
    query_max_limit: int = 100

    @model_validator(mode="after")
    def validate_production_api_key(self) -> "Settings":
        if self.environment.casefold() in {"production", "prod"} and (
            not self.llm_wiki_api_key or len(self.llm_wiki_api_key) < 32
        ):
            raise ValueError(
                "LLM_WIKI_API_KEY must contain at least 32 characters in production"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
