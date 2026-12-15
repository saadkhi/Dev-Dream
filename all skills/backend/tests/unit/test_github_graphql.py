import json
from pathlib import Path

import httpx
import pytest

from app.collectors.github_graphql import GitHubGraphQLAdapter
from app.config import Settings
from app.schemas.ingestion import AdapterError, AuthenticationError, DiscoveryRequest, TransientSourceError

FIXTURES = Path(__file__).parents[1] / "fixtures" / "github"


def response_from_fixture(name: str) -> httpx.Response:
    body = json.loads((FIXTURES / name).read_text())
    return httpx.Response(200, json=body)


def test_two_page_fixture_is_normalized_and_private_or_null_nodes_are_skipped():
    pages = [response_from_fixture("page1.json"), response_from_fixture("page2.json")]
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        return pages.pop(0)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GitHubGraphQLAdapter(
        Settings(github_token="fixture-token", github_rate_limit_reserve=0),
        client=client,
        sleep_fn=lambda _: None,
    )
    first = adapter.discover(DiscoveryRequest(query="topic:agents is:public", page_size=50))
    second = adapter.discover(
        DiscoveryRequest(query="topic:agents is:public", cursor=first.next_cursor, page_size=50)
    )
    assert first.reported_total == 2
    assert first.has_more is True
    assert len(first.candidates) == 1
    assert len(first.warnings) == 2
    assert first.candidates[0].metadata.is_private is False
    assert second.has_more is False
    assert second.candidates[0].metadata.name_with_owner == "renamed-owner/agent-demo"
    assert second.candidates[0].metadata.stars == 7
    assert len(calls) == 2
    assert calls[1]["variables"]["cursor"] == "synthetic-cursor-1"
    adapter.close()
    client.close()


def test_graphql_http_200_errors_are_not_treated_as_success():
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"errors": [{"message": "bad query"}]})
        )
    )
    adapter = GitHubGraphQLAdapter(Settings(github_token="fixture-token"), client=client)
    with pytest.raises(AdapterError):
        adapter.discover(DiscoveryRequest(query="bad query"))
    client.close()


def test_unauthorized_response_is_permanent_and_redacted():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(401)))
    adapter = GitHubGraphQLAdapter(Settings(github_token="fixture-token"), client=client)
    with pytest.raises(AuthenticationError):
        adapter.discover(DiscoveryRequest(query="topic:agents"))
    client.close()


def test_transport_retry_budget_is_bounded_without_real_delays():
    attempts = []

    def handler(request):
        attempts.append(request)
        raise httpx.ReadTimeout("synthetic timeout")
    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GitHubGraphQLAdapter(
        Settings(github_token="fixture-token"),
        client=client,
        sleep_fn=lambda _: None,
    )
    with pytest.raises(TransientSourceError):
        adapter.discover(DiscoveryRequest(query="topic:agents"))
    assert len(attempts) == adapter.attempts
    client.close()


def test_short_retry_after_is_honored_within_the_retry_budget():
    responses = [
        httpx.Response(429, headers={"Retry-After": "0.5", "X-RateLimit-Remaining": "0"}),
        response_from_fixture("page2.json"),
    ]
    calls = []
    delays = []

    def handler(request):
        calls.append(request)
        return responses.pop(0)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GitHubGraphQLAdapter(
        Settings(github_token="fixture-token", github_rate_limit_reserve=0),
        client=client,
        sleep_fn=delays.append,
    )
    result = adapter.discover(DiscoveryRequest(query="topic:agents is:public"))
    assert result.candidates[0].metadata.stars == 7
    assert len(calls) == 2
    assert delays == [0.5]
    client.close()


def test_long_retry_after_is_reported_without_unbounded_sleep():
    delays = []
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                429,
                headers={"Retry-After": "60", "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1796817600"},
            )
        )
    )
    adapter = GitHubGraphQLAdapter(
        Settings(github_token="fixture-token"),
        client=client,
        sleep_fn=delays.append,
    )
    from app.schemas.ingestion import RateLimitError

    with pytest.raises(RateLimitError) as exc:
        adapter.discover(DiscoveryRequest(query="topic:agents"))
    assert exc.value.retry_after_seconds == 60
    assert exc.value.reset_at == "1796817600"
    assert delays == []
    client.close()
