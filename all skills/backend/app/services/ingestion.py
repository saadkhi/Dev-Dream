import hashlib
import re
import unicodedata
from datetime import date, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    DiscoveryJob,
    DiscoveryShard,
    Repository,
    Resource,
    ResourceCategory,
    ResourceSnapshot,
    ResourceSource,
    ReviewQueue,
)
from app.schemas.ingestion import Candidate, DiscoveryPage
from app.services.classification import matching_categories
from app.services.validation import CandidateRejected, validate_candidate


def _slug_for(candidate: Candidate) -> str:
    raw = unicodedata.normalize("NFKD", candidate.metadata.name_with_owner).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")[:72] or "repository"
    suffix = hashlib.sha256(candidate.external_id.encode()).hexdigest()[:12]
    return f"{base}-{suffix}"


def _repo_values(candidate: Candidate) -> dict:
    data = candidate.metadata
    return {
        "name_with_owner": data.name_with_owner,
        "canonical_url": str(candidate.canonical_url),
        "homepage_url": str(data.homepage_url) if data.homepage_url else None,
        "description": data.description,
        "stars": data.stars,
        "forks": data.forks,
        "language": data.language,
        "license_spdx_id": data.license_spdx_id,
        "topics": data.topics,
        "github_created_at": data.github_created_at,
        "github_updated_at": data.github_updated_at,
        "github_pushed_at": data.github_pushed_at,
        "is_archived": data.is_archived,
        "is_fork": data.is_fork,
        "default_branch": data.default_branch,
        "head_sha": data.head_sha,
    }


def ingest_candidate(session: Session, candidate: Candidate, *, job_id=None) -> str:
    if candidate.external_id:
        session.execute(select(func.pg_advisory_xact_lock(func.hashtext(candidate.external_id))))
    try:
        validate_candidate(candidate)
    except CandidateRejected as exc:
        if exc.reason_code != "private_repository":
            session.add(
                ReviewQueue(
                    job_id=job_id,
                    candidate_key=(candidate.external_id[:255] if candidate.external_id else None),
                    reason_code=exc.reason_code,
                    evidence={"source": candidate.source, "url_host": "github.com"},
                )
            )
        return "rejected"

    observed_at = candidate.observed_at.astimezone(timezone.utc)
    repository = session.scalar(
        select(Repository)
        .where(Repository.github_node_id == candidate.external_id)
        .with_for_update()
    )
    is_new = repository is None
    is_current = is_new or repository.last_refreshed_at is None or observed_at >= repository.last_refreshed_at
    if is_new:
        repository = Repository(github_node_id=candidate.external_id, **_repo_values(candidate))
        session.add(repository)
        session.flush()
    elif is_current:
        for key, value in _repo_values(candidate).items():
            setattr(repository, key, value)

    assert repository is not None
    repository.last_seen_at = max(repository.last_seen_at, observed_at)
    if is_current:
        repository.last_refreshed_at = observed_at
    session.flush()

    resource = session.scalar(select(Resource).where(Resource.stable_key == f"github:repo:{candidate.external_id}"))
    if resource is None:
        resource = Resource(
            kind="repository",
            stable_key=f"github:repo:{candidate.external_id}",
            slug=_slug_for(candidate),
            name=candidate.metadata.name_with_owner,
            description=candidate.metadata.description,
            canonical_url=str(candidate.canonical_url),
            repository_id=repository.id,
            publication_status="published",
            verification_status="source_verified",
            static_scan_status="not_scanned",
            metadata_json={"provider_version": candidate.provider_version},
        )
        session.add(resource)
        session.flush()
    elif resource.repository_id != repository.id:
        raise CandidateRejected("resource_repository_conflict")
    elif is_current:
        resource.name = candidate.metadata.name_with_owner
        resource.description = candidate.metadata.description
        resource.canonical_url = str(candidate.canonical_url)
        resource.publication_status = "published"
        resource.verification_status = "source_verified"
        resource.metadata_json = {"provider_version": candidate.provider_version}

    source = session.scalar(
        select(ResourceSource).where(
            ResourceSource.resource_id == resource.id,
            ResourceSource.source_type == "github",
            ResourceSource.external_id == candidate.external_id,
        )
    )
    evidence = {
        "observed_at": observed_at.isoformat(),
        "provider_version": candidate.provider_version,
        "query": str(candidate.evidence.get("query", ""))[:256],
        "content_hash": candidate.content_hash,
    }
    if source is None:
        source = ResourceSource(
            resource_id=resource.id,
            source_type="github",
            source_url=str(candidate.canonical_url),
            external_id=candidate.external_id,
            evidence=evidence,
        )
        session.add(source)
    elif observed_at >= source.last_seen_at:
        source.last_seen_at = max(source.last_seen_at, observed_at)
        source.source_url = str(candidate.canonical_url)
        source.evidence = evidence

    if is_current:
        category_matches = matching_categories(candidate, session)
        desired_category_ids = {category.id for category, _ in category_matches}
        existing_links = session.scalars(
            select(ResourceCategory).where(ResourceCategory.resource_id == resource.id)
        ).all()
        for link in existing_links:
            if link.category_id not in desired_category_ids:
                session.delete(link)
        for category, reason in category_matches:
            link = session.get(ResourceCategory, (resource.id, category.id))
            if link is None:
                session.add(
                    ResourceCategory(
                        resource_id=resource.id,
                        category_id=category.id,
                        assignment_method="rule",
                        evidence=reason[:500],
                    )
                )

    observed_date: date = observed_at.date()
    snapshot = session.scalar(
        select(ResourceSnapshot).where(
            ResourceSnapshot.repository_id == repository.id,
            ResourceSnapshot.observed_date == observed_date,
        )
    )
    if snapshot is None:
        session.add(
            ResourceSnapshot(
                repository_id=repository.id,
                observed_date=observed_date,
                observed_at=observed_at,
                stars=candidate.metadata.stars,
                forks=candidate.metadata.forks,
            )
        )
    elif observed_at >= snapshot.observed_at:
        snapshot.observed_at = observed_at
        snapshot.stars = candidate.metadata.stars
        snapshot.forks = candidate.metadata.forks
    return "inserted" if is_new else "updated"


def persist_page(
    session: Session,
    shard_id,
    page: DiscoveryPage,
) -> dict[str, int]:
    shard = session.get(DiscoveryShard, shard_id, with_for_update=True)
    if shard is None:
        raise ValueError("Discovery shard not found.")
    counts = {"inserted": 0, "updated": 0, "rejected": 0}
    for candidate in page.candidates:
        outcome = ingest_candidate(session, candidate, job_id=shard.job_id)
        counts[outcome] += 1
    shard.cursor = page.next_cursor
    shard.page_count += 1
    shard.result_count += len(page.candidates)
    shard.reported_total = page.reported_total
    shard.status = "running" if page.has_more else "succeeded"
    job = session.get(DiscoveryJob, shard.job_id, with_for_update=True)
    if job is not None:
        counters = dict(job.counters or {})
        for key, value in counts.items():
            counters[key] = int(counters.get(key, 0)) + value
        counters["requests"] = int(counters.get("requests", 0)) + 1
        counters["pages"] = int(counters.get("pages", 0)) + 1
        job.counters = counters
    return counts


def create_review_for_page(session: Session, job_id, candidate_key: str, reason_code: str) -> None:
    session.add(
        ReviewQueue(
            job_id=job_id,
            candidate_key=candidate_key[:255],
            reason_code=reason_code[:100],
            evidence={"source": "github"},
        )
    )
