from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://directory:directory_dev@db:5432/directory"
    github_token: str = ""
    github_graphql_url: str = "https://api.github.com/graphql"
    github_page_size: int = Field(default=50, ge=1, le=100)
    github_max_pages: int = Field(default=20, ge=1, le=1000)
    github_max_requests_per_run: int = Field(default=100, ge=1, le=1000)
    github_max_results_per_shard: int = Field(default=1000, ge=1, le=1000)
    github_rate_limit_reserve: int = Field(default=100, ge=0)
    github_http_timeout_seconds: float = Field(default=30, gt=0, le=120)
    cors_allowed_origins: str = "http://localhost:3000"
    log_level: str = "INFO"

    @field_validator("github_graphql_url")
    @classmethod
    def require_https_github_endpoint(cls, value: str) -> str:
        from urllib.parse import urlparse

        parsed = urlparse(value)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "api.github.com"
            or parsed.path != "/graphql"
            or parsed.port is not None
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("GitHub GraphQL endpoint must be exactly https://api.github.com/graphql")
        return value

    @model_validator(mode="after")
    def reject_development_secrets_in_production(self):
        if self.app_env.lower() == "production":
            if "directory_dev" in self.database_url or not self.database_url:
                raise ValueError("Production requires a non-development database URL")
            if self.github_token.strip().lower() in {"", "your_token", "changeme"}:
                raise ValueError("Production live ingestion requires an authorized GitHub token")
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
