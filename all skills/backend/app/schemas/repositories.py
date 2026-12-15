from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategorySummary(BaseModel):
    slug: str
    name: str


class RepositoryListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    description: str | None
    canonical_url: str
    stars: int
    forks: int
    language: str | None
    license_spdx_id: str | None
    topics: list[str]
    is_archived: bool
    github_pushed_at: datetime | None
    last_seen_at: datetime
    categories: list[CategorySummary] = Field(default_factory=list)


class RepositoryDetail(RepositoryListItem):
    id: UUID
    homepage_url: str | None
    github_created_at: datetime | None
    github_updated_at: datetime | None
    default_branch: str | None
    head_sha: str | None
    verification_status: str
    static_scan_status: str
    source_type: str
    source_url: str
    source_first_seen_at: datetime
    snapshot_date: date | None
    snapshot_stars: int | None


class RepositoryPage(BaseModel):
    items: list[RepositoryListItem]
    page: int
    page_size: int
    total: int
    has_next: bool


class CategoryResponse(BaseModel):
    slug: str
    name: str
    description: str | None
    repository_count: int
