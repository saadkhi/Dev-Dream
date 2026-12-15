import argparse
import json
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text

from app.collectors.github_graphql import GitHubGraphQLAdapter
from app.config import get_settings
from app.database import SessionLocal, engine
from app.models import (
    Category,
    DiscoveryJob,
    DiscoveryQuery,
    Repository,
    Resource,
    ReviewQueue,
)
from app.services.discovery import create_job, get_or_create_query, run_job
from app.services.ingestion import ingest_candidate


def _has_live_token(token: str) -> bool:
    normalized = token.strip().lower()
    return bool(normalized) and normalized not in {"changeme", "your_token", "github_token"}


def seed_catalog() -> None:
    seed_dir = Path(__file__).parent / "seed"
    categories = json.loads((seed_dir / "categories.json").read_text())
    queries = json.loads((seed_dir / "discovery_queries.json").read_text())
    with SessionLocal() as session:
        with session.begin():
            category_by_slug = {}
            for item in categories:
                category = session.scalar(select(Category).where(Category.slug == item["slug"]))
                if category is None:
                    category = Category(slug=item["slug"], name=item["name"])
                    session.add(category)
                category.name = item["name"]
                category.description = item["description"]
                category_by_slug[item["slug"]] = category
            session.flush()
            for item in queries:
                record = session.scalar(
                    select(DiscoveryQuery).where(DiscoveryQuery.query_key == item["key"])
                )
                if record is None:
                    record = DiscoveryQuery(
                        source="github",
                        query_key=item["key"],
                        query_text=item["query"],
                    )
                    session.add(record)
                record.query_text = item["query"]
                record.category_id = category_by_slug[item["category"]].id
                record.enabled = item["enabled"]
                record.priority = item["priority"]
    print(f"Seeded {len(categories)} categories and {len(queries)} GitHub queries.")


def _query_record(query_key: str | None, query: str | None) -> DiscoveryQuery:
    with SessionLocal() as session:
        record = get_or_create_query(session, query_key=query_key, query_text=query)
        session.expunge(record)
        return record


def _run_query(record: DiscoveryQuery, max_pages: int, max_requests: int) -> DiscoveryJob:
    with engine.connect() as lock_connection:
        lock_name = f"github-discovery:{record.query_key}"
        acquired = lock_connection.execute(
            text("SELECT pg_try_advisory_lock(hashtext(:lock_name))"),
            {"lock_name": lock_name},
        ).scalar()
        lock_connection.commit()
        if not acquired:
            raise RuntimeError("A discovery run for this query is already active.")
        try:
            with SessionLocal() as session:
                job = create_job(
                    session,
                    record,
                    max_pages=max_pages,
                    max_requests=max_requests,
                )
                adapter = GitHubGraphQLAdapter()
                try:
                    job = run_job(
                        session,
                        job.id,
                        adapter,
                        max_pages=max_pages,
                        max_requests=max_requests,
                    )
                    print(
                        f"job={job.id} status={job.status} counters={json.dumps(job.counters, sort_keys=True)}"
                    )
                    return job
                finally:
                    adapter.close()
        finally:
            lock_connection.execute(
                text("SELECT pg_advisory_unlock(hashtext(:lock_name))"),
                {"lock_name": lock_name},
            )
            lock_connection.commit()


def discover(args) -> int:
    settings = get_settings()
    if not _has_live_token(settings.github_token):
        print("Live discovery requires GITHUB_TOKEN; no job was started.", file=sys.stderr)
        return 2

    max_requests = min(args.max_requests or settings.github_max_requests_per_run, settings.github_max_requests_per_run)
    max_pages = min(args.max_pages or settings.github_max_pages, settings.github_max_pages)
    records: list[DiscoveryQuery] = []
    if args.enabled:
        with SessionLocal() as session:
            records = list(
                session.scalars(
                    select(DiscoveryQuery)
                    .where(DiscoveryQuery.enabled.is_(True), DiscoveryQuery.source == "github")
                    .order_by(DiscoveryQuery.priority, DiscoveryQuery.query_key)
                ).all()
            )
            for record in records:
                session.expunge(record)
    else:
        records.append(_query_record(args.query_key, args.query))

    requests_left = max_requests
    exit_code = 0
    for record in records:
        if requests_left <= 0:
            print("Run request budget exhausted; remaining queries were not started.", file=sys.stderr)
            return 2
        try:
            job = _run_query(record, max_pages, requests_left)
        except Exception as exc:
            print(f"Discovery failed: {type(exc).__name__}", file=sys.stderr)
            exit_code = 1
            continue
        used = int((job.counters or {}).get("requests", 0))
        requests_left = max(0, requests_left - used)
        if job.status != "succeeded":
            exit_code = 2 if job.status == "partial" else 1
    return exit_code


def resume(args) -> int:
    settings = get_settings()
    if not _has_live_token(settings.github_token):
        print("Live resume requires GITHUB_TOKEN.", file=sys.stderr)
        return 2
    try:
        job_id = UUID(args.job_id)
    except ValueError:
        print("job-id must be a UUID.", file=sys.stderr)
        return 2
    with SessionLocal() as session:
        job = session.get(DiscoveryJob, job_id)
        if job is None:
            print("Discovery job not found.", file=sys.stderr)
            return 1
        record = session.get(DiscoveryQuery, job.query_id) if job.query_id else None
        if record is None:
            print("Discovery job has no resumable query record.", file=sys.stderr)
            return 1
        session.expunge(job)
        session.expunge(record)
    try:
        result = _run_existing_job(job.id, record.query_key, args.max_pages, args.max_requests)
    except Exception as exc:
        print(f"Resume failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    return 0 if result.status == "succeeded" else 2 if result.status == "partial" else 1


def _run_existing_job(job_id: UUID, query_key: str, max_pages: int | None, max_requests: int | None):
    with engine.connect() as lock_connection:
        lock_name = f"github-discovery:{query_key}"
        acquired = lock_connection.execute(
            text("SELECT pg_try_advisory_lock(hashtext(:lock_name))"),
            {"lock_name": lock_name},
        ).scalar()
        lock_connection.commit()
        if not acquired:
            raise RuntimeError("A discovery run for this query is already active.")
        try:
            with SessionLocal() as session:
                adapter = GitHubGraphQLAdapter()
                try:
                    job = run_job(
                        session,
                        job_id,
                        adapter,
                        max_pages=max_pages,
                        max_requests=max_requests,
                    )
                    print(f"job={job.id} status={job.status} counters={json.dumps(job.counters, sort_keys=True)}")
                    return job
                finally:
                    adapter.close()
        finally:
            lock_connection.execute(
                text("SELECT pg_advisory_unlock(hashtext(:lock_name))"),
                {"lock_name": lock_name},
            )
            lock_connection.commit()


def refresh(args) -> int:
    from datetime import datetime, timezone

    settings = get_settings()
    if not _has_live_token(settings.github_token):
        print("Live refresh requires GITHUB_TOKEN.", file=sys.stderr)
        return 2
    try:
        repo_id = UUID(args.repository_id)
    except ValueError:
        print("repository-id must be a UUID.", file=sys.stderr)
        return 2

    with SessionLocal() as session:
        repository = session.get(Repository, repo_id)
        if repository is None:
            print("Repository not found.", file=sys.stderr)
            return 1
        job = DiscoveryJob(
            source="github",
            status="running",
            started_at=datetime.now(timezone.utc),
            counters={"requests": 0, "inserted": 0, "updated": 0, "rejected": 0, "failures": 0},
            configuration={"operation": "refresh", "repository_id": str(repo_id)},
        )
        session.add(job)
        session.commit()
        adapter = GitHubGraphQLAdapter()
        try:
            try:
                candidate = adapter.refresh(repository.github_node_id)
            except Exception as exc:
                job.status = "failed"
                job.last_error = type(exc).__name__
                job.finished_at = datetime.now(timezone.utc)
                job.counters = {**job.counters, "requests": 1, "failures": 1}
                session.commit()
                print(f"Refresh failed: {type(exc).__name__}", file=sys.stderr)
                return 1
            if candidate is None:
                session.add(
                    ReviewQueue(
                        job_id=job.id,
                        candidate_key=repository.github_node_id,
                        reason_code="refresh_not_public_or_unavailable",
                        evidence={"source": "github"},
                    )
                )
                job.status = "partial"
                job.last_error = "refresh_not_public_or_unavailable"
                job.finished_at = datetime.now(timezone.utc)
                job.counters = {**job.counters, "requests": 1}
                session.commit()
                return 2
            if candidate.metadata.is_private:
                resource = session.scalar(
                    select(Resource).where(
                        Resource.repository_id == repository.id,
                        Resource.kind == "repository",
                    )
                )
                if resource is not None:
                    resource.publication_status = "hidden"
                repository.last_seen_at = max(repository.last_seen_at, candidate.observed_at)
                if repository.last_refreshed_at is None or candidate.observed_at >= repository.last_refreshed_at:
                    repository.last_refreshed_at = candidate.observed_at
                job.status = "succeeded"
                job.last_error = None
                job.finished_at = datetime.now(timezone.utc)
                job.configuration = {**job.configuration, "visibility": "private"}
                job.counters = {**job.counters, "requests": 1, "hidden": int(resource is not None)}
                session.commit()
                print(f"Refresh job {job.id}: repository visibility recorded; public listing hidden.")
                return 0
            outcome = ingest_candidate(session, candidate)
            job.status = "partial" if outcome == "rejected" else "succeeded"
            job.finished_at = datetime.now(timezone.utc)
            job.counters = {**job.counters, "requests": 1, outcome: 1}
            session.commit()
            print(f"Refresh job {job.id}: {job.status} ({outcome}).")
            return 0 if job.status == "succeeded" else 2
        finally:
            adapter.close()

def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("seed")

    discovery = subparsers.add_parser("discover")
    discovery.add_argument("--source", choices=["github"], default="github")
    discovery.add_argument("--query-key")
    discovery.add_argument("--query")
    discovery.add_argument("--enabled", action="store_true")
    discovery.add_argument("--max-pages", type=int)
    discovery.add_argument("--max-requests", type=int)

    resume_parser = subparsers.add_parser("resume")
    resume_parser.add_argument("--job-id", required=True)
    resume_parser.add_argument("--max-pages", type=int)
    resume_parser.add_argument("--max-requests", type=int)

    refresh_parser = subparsers.add_parser("refresh")
    refresh_parser.add_argument("--repository-id", required=True)

    args = parser.parse_args()
    if args.command == "seed":
        seed_catalog()
        return
    if args.command == "discover":
        raise SystemExit(discover(args))
    if args.command == "resume":
        raise SystemExit(resume(args))
    if args.command == "refresh":
        raise SystemExit(refresh(args))


if __name__ == "__main__":
    main()
