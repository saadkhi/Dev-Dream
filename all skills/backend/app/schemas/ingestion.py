from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DiscoveryRequest(StrictModel):
    query: str = Field(min_length=1, max_length=256)
    cursor: str | None = Field(default=None, max_length=2048)
    page_size: int = Field(default=50, ge=1, le=100)


class RepositoryMetadata(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    name_with_owner: str = Field(min_length=3, max_length=400)
    description: str | None = Field(default=None, max_length=2000)
    canonical_url: HttpUrl
    homepage_url: HttpUrl | None = None
    stars: int = Field(ge=0)
    forks: int = Field(ge=0)
    language: str | None = Field(default=None, max_length=120)
    license_spdx_id: str | None = Field(default=None, max_length=120)
    topics: list[str] = Field(default_factory=list, max_length=100)
    github_created_at: datetime | None = None
    github_updated_at: datetime | None = None
    github_pushed_at: datetime | None = None
    is_archived: bool = False
    is_fork: bool = False
    is_private: bool = False
    default_branch: str | None = Field(default=None, max_length=255)
    head_sha: str | None = Field(default=None, max_length=128)


class Candidate(StrictModel):
    source: Literal["github"]
    kind: Literal["repository"] = "repository"
    external_id: str = Field(min_length=1, max_length=255)
    canonical_url: HttpUrl
    observed_at: datetime
    metadata: RepositoryMetadata
    content_hash: str | None = Field(default=None, max_length=128)
    evidence: dict[str, Any] = Field(default_factory=dict)
    provider_version: str = Field(default="github-graphql-v1", max_length=100)

    @field_validator("observed_at")
    @classmethod
    def require_aware_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone.")
        return value.astimezone(timezone.utc)


class RateLimitState(StrictModel):
    cost: int | None = None
    remaining: int | None = None
    reset_at: datetime | None = None


class DiscoveryPage(StrictModel):
    candidates: list[Candidate]
    next_cursor: str | None = None
    has_more: bool
    reported_total: int | None = None
    rate_limit: RateLimitState = Field(default_factory=RateLimitState)
    warnings: list[str] = Field(default_factory=list)


class AdapterError(Exception):
    pass


class TransientSourceError(AdapterError):
    pass


class RateLimitError(TransientSourceError):
    def __init__(
        self,
        message: str,
        *,
        retry_after_seconds: float | None = None,
        reset_at: str | None = None,
    ) -> None:
        self.retry_after_seconds = retry_after_seconds
        self.reset_at = reset_at
        super().__init__(message)


class AuthenticationError(AdapterError):
    pass


class PermanentSourceError(AdapterError):
    pass


class MalformedResponseError(TransientSourceError):
    pass


class RefreshNotSupported(AdapterError):
    pass
