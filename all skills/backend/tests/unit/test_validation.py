from datetime import datetime, timezone

import pytest

from app.schemas.ingestion import Candidate
from app.services.validation import CandidateRejected, validate_candidate


def candidate(**changes):
    metadata = {
        "name": "agent-kit",
        "name_with_owner": "example/agent-kit",
        "description": None,
        "canonical_url": "https://github.com/example/agent-kit",
        "homepage_url": None,
        "stars": 0,
        "forks": 0,
        "language": None,
        "license_spdx_id": None,
        "topics": [],
        "github_created_at": None,
        "github_updated_at": None,
        "github_pushed_at": None,
        "is_archived": False,
        "is_fork": False,
        "is_private": False,
        "default_branch": None,
        "head_sha": None,
    }
    raw = {
        "source": "github",
        "kind": "repository",
        "external_id": "NODE_EXAMPLE",
        "canonical_url": "https://github.com/example/agent-kit",
        "observed_at": datetime.now(timezone.utc),
        "metadata": metadata,
        "evidence": {"query": "synthetic test query"},
    }
    if "metadata" in changes:
        metadata.update(changes.pop("metadata"))
    raw.update(changes)
    return Candidate.model_validate(raw)


def test_accepts_public_canonical_github_repository():
    validate_candidate(candidate())


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"metadata": {"name": "private", "name_with_owner": "org/private", "canonical_url": "https://github.com/org/private", "is_private": True}}, "private_repository"),
        ({"canonical_url": "https://github.com.evil.test/a/b"}, "invalid_canonical_url"),
        ({"canonical_url": "https://github.com/a/b?token=secret"}, "invalid_canonical_url"),
        ({"canonical_url": "http://github.com/a/b"}, "invalid_canonical_url"),
    ],
)
def test_rejects_unsafe_or_private_candidate(changes, reason):
    with pytest.raises(CandidateRejected) as exc:
        validate_candidate(candidate(**changes))
    assert reason in str(exc.value)
