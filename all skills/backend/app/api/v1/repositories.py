from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import ResourceSource
from app.schemas.repositories import (
    CategoryResponse,
    CategorySummary,
    RepositoryDetail,
    RepositoryListItem,
    RepositoryPage,
)
from app.services.repository_service import categories_with_counts, latest_snapshot
from app.services.search import get_repository, list_repositories

router = APIRouter()


def _list_item(resource, repository) -> RepositoryListItem:
    categories = [
        CategorySummary(slug=link.category.slug, name=link.category.name)
        for link in sorted(resource.category_links, key=lambda item: item.category.name)
    ]
    return RepositoryListItem(
        slug=resource.slug,
        name=resource.name,
        description=resource.description,
        canonical_url=repository.canonical_url,
        stars=repository.stars,
        forks=repository.forks,
        language=repository.language,
        license_spdx_id=repository.license_spdx_id,
        topics=repository.topics or [],
        is_archived=repository.is_archived,
        github_pushed_at=repository.github_pushed_at,
        last_seen_at=repository.last_seen_at,
        categories=categories,
    )


@router.get("/repositories", response_model=RepositoryPage)
def repositories(
    q: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=100),
    language: str | None = Query(default=None, max_length=120),
    min_stars: int = Query(default=0, ge=0, le=2_147_483_647),
    include_archived: bool = False,
    sort: Literal["stars", "recent", "updated"] = "stars",
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> RepositoryPage:
    q = q.strip() if q else None
    rows, total = list_repositories(
        session,
        q=q or None,
        category=category,
        language=language,
        min_stars=min_stars,
        include_archived=include_archived,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    items = [_list_item(resource, repository) for resource, repository in rows]
    return RepositoryPage(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        has_next=page * page_size < total,
    )


@router.get("/repositories/{slug}", response_model=RepositoryDetail)
def repository_detail(
    slug: str = Path(min_length=1, max_length=120),
    session: Session = Depends(get_session),
) -> RepositoryDetail:
    row = get_repository(session, slug)
    if row is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    resource, repository = row
    source = session.scalar(
        select(ResourceSource)
        .where(ResourceSource.resource_id == resource.id, ResourceSource.source_type == "github")
        .order_by(ResourceSource.last_seen_at.desc())
        .limit(1)
    )
    snapshot = latest_snapshot(session, repository.id)
    return RepositoryDetail(
        **_list_item(resource, repository).model_dump(),
        id=repository.id,
        homepage_url=repository.homepage_url,
        github_created_at=repository.github_created_at,
        github_updated_at=repository.github_updated_at,
        default_branch=repository.default_branch,
        head_sha=repository.head_sha,
        verification_status=resource.verification_status,
        static_scan_status=resource.static_scan_status,
        source_type=source.source_type if source else "unknown",
        source_url=source.source_url if source else repository.canonical_url,
        source_first_seen_at=source.first_seen_at if source else repository.first_seen_at,
        snapshot_date=snapshot.observed_date if snapshot else None,
        snapshot_stars=snapshot.stars if snapshot else None,
    )


@router.get("/categories", response_model=list[CategoryResponse])
def categories(session: Session = Depends(get_session)) -> list[CategoryResponse]:
    return [
        CategoryResponse(
            slug=category.slug,
            name=category.name,
            description=category.description,
            repository_count=count,
        )
        for category, count in categories_with_counts(session)
    ]
