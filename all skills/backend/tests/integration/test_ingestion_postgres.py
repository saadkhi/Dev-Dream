import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database import SessionLocal
from app.models import Repository, Resource, ResourceSnapshot, ResourceSource
from app.schemas.ingestion import Candidate
from app.services.ingestion import ingest_candidate
from app.services.search import list_repositories


def make_candidate(
    stars: int,
    observed_at: datetime,
    *,
    node_id: str = "SYNTHETIC_INTEGRATION_NODE",
    name_with_owner: str = "example-owner/integration-fixture",
    language: str | None = "Python",
) -> Candidate:
    url = "https://github.com/" + name_with_owner
    return Candidate(
        source="github",
        kind="repository",
        external_id=node_id,
        canonical_url=url,
        observed_at=observed_at,
        metadata={
            "name": name_with_owner.split("/")[-1],
            "name_with_owner": name_with_owner,
            "description": "Synthetic integration fixture; never live data.",
            "canonical_url": url,
            "stars": stars,
            "forks": 1,
            "language": language,
            "topics": ["agent-framework"],
            "is_private": False,
        },
        evidence={"query": "synthetic integration fixture"},
    )


@pytest.fixture
def database_session():
    settings = get_settings()
    test_url = os.getenv("TEST_DATABASE_URL", "")
    if (
        settings.app_env != "testing"
        or not test_url
        or not make_url(settings.database_url).database.endswith("_test")
    ):
        pytest.skip("Requires a disposable PostgreSQL database with a _test database name.")
    session = SessionLocal()
    transaction = session.begin()
    try:
        yield session
    finally:
        transaction.rollback()
        session.close()


def test_upsert_is_idempotent_and_updates_one_daily_snapshot(database_session):
    first_time = datetime.now(timezone.utc)
    assert ingest_candidate(database_session, make_candidate(4, first_time)) == "inserted"
    assert ingest_candidate(database_session, make_candidate(7, first_time + timedelta(minutes=2))) == "updated"
    repository = database_session.scalar(
        select(Repository).where(Repository.github_node_id == "SYNTHETIC_INTEGRATION_NODE")
    )
    assert repository is not None
    assert repository.stars == 7
    assert database_session.scalar(select(func.count(Resource.id)).where(Resource.stable_key == "github:repo:SYNTHETIC_INTEGRATION_NODE")) == 1
    assert database_session.scalar(select(func.count(ResourceSource.id)).where(ResourceSource.external_id == "SYNTHETIC_INTEGRATION_NODE")) == 1
    assert database_session.scalar(select(func.count(ResourceSnapshot.id)).where(ResourceSnapshot.repository_id == repository.id)) == 1

def test_stale_candidate_does_not_replace_newer_repository_metadata(database_session):
    now = datetime.now(timezone.utc)
    ingest_candidate(database_session, make_candidate(22, now + timedelta(minutes=4)))
    ingest_candidate(database_session, make_candidate(3, now - timedelta(days=1)))
    repository = database_session.scalar(
        select(Repository).where(Repository.github_node_id == "SYNTHETIC_INTEGRATION_NODE")
    )
    assert repository is not None
    assert repository.stars == 22


def test_repository_filters_and_equal_star_sort_are_stable(database_session):
    observed_at = datetime.now(timezone.utc)
    ingest_candidate(database_session, make_candidate(15, observed_at))
    ingest_candidate(
        database_session,
        make_candidate(
            15,
            observed_at,
            node_id="SYNTHETIC_SECOND_INTEGRATION_NODE",
            name_with_owner="example-owner/second-fixture",
            language="Rust",
        ),
    )
    first_rows, total = list_repositories(
        database_session,
        q=None,
        category=None,
        language=None,
        min_stars=0,
        include_archived=False,
        sort="stars",
        page=1,
        page_size=1,
    )
    second_rows, _ = list_repositories(
        database_session,
        q=None,
        category=None,
        language=None,
        min_stars=0,
        include_archived=False,
        sort="stars",
        page=2,
        page_size=1,
    )
    assert total == 2
    assert first_rows[0][1].id < second_rows[0][1].id
    rust_rows, rust_total = list_repositories(
        database_session,
        q=None,
        category=None,
        language="Rust",
        min_stars=0,
        include_archived=False,
        sort="stars",
        page=1,
        page_size=10,
    )
    assert rust_total == 1
    assert rust_rows[0][1].language == "Rust"


def test_database_rejects_negative_repository_counts(database_session):
    database_session.add(
        Repository(
            github_node_id="SYNTHETIC_INVALID_NODE",
            name_with_owner="example-owner/negative",
            canonical_url="https://github.com/example-owner/negative",
            stars=-1,
            forks=0,
            topics=[],
            is_archived=False,
            is_fork=False,
        )
    )
    with pytest.raises(IntegrityError):
        database_session.flush()
