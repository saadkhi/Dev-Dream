import hashlib
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.collectors.base import SourceAdapter
from app.config import Settings, get_settings
from app.models import DiscoveryJob, DiscoveryQuery, DiscoveryShard
from app.schemas.ingestion import (
    DiscoveryRequest,
    RateLimitError,
    TransientSourceError,
)
from app.services.ingestion import persist_page
from app.services.partitioning import partition_query


def create_job(
    session: Session,
    query_record: DiscoveryQuery,
    *,
    max_pages: int,
    max_requests: int,
    settings: Settings | None = None,
) -> DiscoveryJob:
    settings = settings or get_settings()
    job = DiscoveryJob(
        query_id=query_record.id,
        source="github",
        status="running",
        started_at=datetime.now(timezone.utc),
        counters={
            "requests": 0,
            "pages": 0,
            "inserted": 0,
            "updated": 0,
            "rejected": 0,
            "failures": 0,
            "partitioned_shards": 0,
        },
        configuration={
            "max_pages": max_pages,
            "max_requests": max_requests,
            "max_results_per_shard": settings.github_max_results_per_shard,
            "query_key": query_record.query_key,
        },
    )
    session.add(job)
    session.flush()
    session.add(
        DiscoveryShard(
            job_id=job.id,
            shard_key="root",
            query_text=query_record.query_text,
            status="queued",
        )
    )
    session.commit()
    session.refresh(job)
    return job


def _add_partition_children(session: Session, job: DiscoveryJob, parent: DiscoveryShard, splits) -> int:
    added = 0
    for label, query_text in splits:
        suffix = hashlib.sha256(query_text.encode()).hexdigest()[:12]
        key = f"{label}-{suffix}"
        existing = session.scalar(
            select(DiscoveryShard.id).where(
                DiscoveryShard.job_id == job.id,
                DiscoveryShard.shard_key == key,
            )
        )
        if existing:
            continue
        session.add(
            DiscoveryShard(
                job_id=job.id,
                shard_key=key,
                query_text=query_text,
                status="queued",
            )
        )
        added += 1
    parent.status = "succeeded" if added or splits else "partial"
    parent.cursor = None
    counters = dict(job.counters or {})
    counters["partitioned_shards"] = int(counters.get("partitioned_shards", 0)) + added
    counters["requests"] = int(counters.get("requests", 0)) + 1
    job.counters = counters
    if not splits:
        job.last_error = "search_cap_unsplittable"
    return added


def run_job(
    session: Session,
    job_id: UUID,
    adapter: SourceAdapter,
    *,
    max_pages: int | None = None,
    max_requests: int | None = None,
    settings: Settings | None = None,
) -> DiscoveryJob:
    settings = settings or get_settings()
    job = session.get(DiscoveryJob, job_id)
    if job is None:
        raise ValueError("Discovery job not found.")
    if job.source != "github":
        raise ValueError("Only GitHub discovery jobs are supported in Phase 1.")
    config = dict(job.configuration or {})
    max_pages = max_pages or int(config.get("max_pages", settings.github_max_pages))
    max_requests = max_requests or int(config.get("max_requests", settings.github_max_requests_per_run))
    max_pages = max(1, min(max_pages, settings.github_max_pages))
    max_requests = max(1, min(max_requests, settings.github_max_requests_per_run))
    max_results = min(int(config.get("max_results_per_shard", settings.github_max_results_per_shard)), 1000)
    requests_used = 0
    processed: set[UUID] = set()

    while requests_used < max_requests:
        statement = (
            select(DiscoveryShard)
            .where(
                DiscoveryShard.job_id == job.id,
                DiscoveryShard.status.in_(("queued", "running", "partial")),
            )
            .order_by(DiscoveryShard.shard_key)
        )
        if processed:
            statement = statement.where(~DiscoveryShard.id.in_(processed))
        shard = session.scalar(statement.limit(1))
        if shard is None:
            break
        shard_id = shard.id
        processed.add(shard_id)
        shard.status = "running"
        pages_used = 0
        session.commit()

        while requests_used < max_requests:
            session.refresh(shard)
            if pages_used >= max_pages:
                shard.status = "partial"
                session.commit()
                break
            page_size = min(settings.github_page_size, 100)
            if shard.result_count < max_results:
                page_size = min(page_size, max_results - shard.result_count)
            if page_size < 1:
                shard.status = "partial"
                session.commit()
                break
            try:
                page = adapter.discover(
                    DiscoveryRequest(
                        query=shard.query_text,
                        cursor=shard.cursor,
                        page_size=page_size,
                    )
                )
            except Exception as exc:
                counters = dict(job.counters or {})
                counters["requests"] = int(counters.get("requests", 0)) + 1
                counters["failures"] = int(counters.get("failures", 0)) + 1
                job.counters = counters
                job.last_error = type(exc).__name__
                if isinstance(exc, RateLimitError):
                    job.configuration = {
                        **(job.configuration or {}),
                        "rate_limit_retry_after_seconds": exc.retry_after_seconds,
                        "rate_limit_reset_at_header": exc.reset_at,
                    }
                shard.status = "partial" if isinstance(exc, (RateLimitError, TransientSourceError)) else "failed"
                session.commit()
                requests_used += 1
                break

            requests_used += 1
            if shard.page_count == 0 and page.reported_total is not None and page.reported_total >= max_results:
                splits = partition_query(shard.query_text)
                shard.reported_total = page.reported_total
                _add_partition_children(session, job, shard, splits)
                if not splits:
                    shard.status = "partial"
                session.commit()
                break

            history_key = "cursor_history:" + str(shard.id)
            cursor_history = list((job.configuration or {}).get(history_key, []))
            next_cursor_hash = (
                hashlib.sha256(page.next_cursor.encode()).hexdigest()
                if page.next_cursor
                else None
            )
            if next_cursor_hash and next_cursor_hash in cursor_history:
                counters = dict(job.counters or {})
                counters["requests"] = int(counters.get("requests", 0)) + 1
                counters["failures"] = int(counters.get("failures", 0)) + 1
                job.counters = counters
                job.last_error = "repeated_cursor"
                job.configuration = {
                    **(job.configuration or {}),
                    "last_warnings": ["Repeated GitHub page cursor; shard checkpoint retained."],
                }
                shard.status = "partial"
                session.commit()
                break

            try:
                persist_page(session, shard.id, page)
            except Exception as exc:
                session.rollback()
                failed_shard = session.get(DiscoveryShard, shard_id)
                failed_job = session.get(DiscoveryJob, job_id)
                if failed_shard is not None:
                    failed_shard.status = "failed"
                if failed_job is not None:
                    counters = dict(failed_job.counters or {})
                    counters["requests"] = int(counters.get("requests", 0)) + 1
                    counters["failures"] = int(counters.get("failures", 0)) + 1
                    failed_job.counters = counters
                    failed_job.last_error = type(exc).__name__
                session.commit()
                break
            pages_used += 1
            current_job = session.get(DiscoveryJob, shard.job_id)
            if current_job is not None:
                config_update = dict(current_job.configuration or {})
                if next_cursor_hash:
                    config_update[history_key] = cursor_history + [next_cursor_hash]
                current_job.configuration = config_update
                counters = dict(current_job.counters or {})
                if page.rate_limit.remaining is not None:
                    counters["rate_limit_remaining"] = page.rate_limit.remaining
                if page.rate_limit.reset_at is not None:
                    counters["rate_limit_reset_at"] = page.rate_limit.reset_at.isoformat()
                current_job.counters = counters
                if page.warnings:
                    current_job.configuration = {
                        **(current_job.configuration or {}),
                        "last_warnings": page.warnings[:10],
                    }
            session.commit()
            session.refresh(shard)
            session.refresh(job)
            if shard.status == "succeeded":
                break
            rate_reserve_reached = page.rate_limit.remaining is not None and (
                page.rate_limit.remaining <= settings.github_rate_limit_reserve
            )
            if rate_reserve_reached or pages_used >= max_pages:
                shard.status = "partial"
                session.commit()
                break

    session.refresh(job)
    statuses = list(
        session.scalars(select(DiscoveryShard.status).where(DiscoveryShard.job_id == job.id)).all()
    )
    if statuses and all(status == "succeeded" for status in statuses):
        job.status = "succeeded"
        job.last_error = None
    elif not statuses or all(status == "failed" for status in statuses):
        job.status = "failed"
    else:
        job.status = "partial"
    job.finished_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(job)
    return job


def get_or_create_query(
    session: Session,
    *,
    query_key: str | None = None,
    query_text: str | None = None,
) -> DiscoveryQuery:
    if query_key:
        record = session.scalar(select(DiscoveryQuery).where(DiscoveryQuery.query_key == query_key))
        if record is None:
            raise ValueError("Unknown discovery query key.")
        if not record.enabled:
            raise ValueError("Discovery query is disabled.")
        return record
    if not query_text or len(query_text) > 256:
        raise ValueError("Supply a GitHub search query from 1 to 256 characters.")
    digest = hashlib.sha256(query_text.encode()).hexdigest()[:16]
    key = f"manual-{digest}"
    record = session.scalar(select(DiscoveryQuery).where(DiscoveryQuery.query_key == key))
    if record is None:
        record = DiscoveryQuery(
            source="github",
            query_key=key,
            query_text=query_text,
            enabled=False,
            priority=1000,
        )
        session.add(record)
        session.flush()
        session.commit()
    return record
