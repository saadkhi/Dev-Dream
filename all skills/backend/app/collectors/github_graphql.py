import json
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import httpx

from app.collectors.base import SourceAdapter
from app.config import Settings, get_settings
from app.schemas.ingestion import (
    AuthenticationError,
    Candidate,
    DiscoveryPage,
    DiscoveryRequest,
    MalformedResponseError,
    PermanentSourceError,
    RateLimitError,
    RateLimitState,
    TransientSourceError,
)


class GitHubGraphQLAdapter(SourceAdapter):
    source = "github"
    attempts = 3
    query_text = (Path(__file__).parent / "queries" / "discover_repositories.graphql").read_text()

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        sleep_fn=time.sleep,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client or httpx.Client(timeout=self.settings.github_http_timeout_seconds)
        self._owns_client = client is None
        self.sleep_fn = sleep_fn

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def discover(self, request: DiscoveryRequest) -> DiscoveryPage:
        token = self.settings.github_token.strip()
        if not token or token.lower() in {"changeme", "your_token", "github_token"}:
            raise AuthenticationError("GITHUB_TOKEN is required for live discovery.")
        payload = {
            "query": self.query_text,
            "variables": {
                "query": request.query,
                "cursor": request.cursor,
                "first": min(request.page_size, self.settings.github_page_size, 100),
            },
        }
        data = self._post(payload, token)
        try:
            search = data["search"]
            if not isinstance(search, dict):
                raise TypeError("search is not an object")
            info = search["pageInfo"]
            if not isinstance(info, dict):
                raise TypeError("pageInfo is not an object")
            raw_nodes = search.get("nodes", [])
            if not isinstance(raw_nodes, list):
                raise TypeError("nodes is not a list")
        except (KeyError, TypeError) as exc:
            raise MalformedResponseError("GitHub GraphQL response is missing required fields.") from exc

        warnings: list[str] = []
        candidates: list[Candidate] = []
        for node in raw_nodes:
            if node is None:
                warnings.append("Skipped a null search node.")
                continue
            if not isinstance(node, dict) or not node.get("id") or not node.get("nameWithOwner"):
                warnings.append("Skipped an incomplete repository node.")
                continue
            if node.get("isPrivate") is not False:
                warnings.append("Skipped a repository not explicitly verified as public.")
                continue
            try:
                candidate = self._candidate(node, request.query)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise MalformedResponseError("GitHub returned a repository with invalid metadata.") from exc
            candidates.append(candidate)

        has_more = bool(info.get("hasNextPage"))
        cursor = info.get("endCursor")
        if has_more and not cursor:
            raise MalformedResponseError("GitHub indicated another page without a cursor.")

        rate = data.get("rateLimit") or {}
        state = RateLimitState(
            cost=rate.get("cost"),
            remaining=rate.get("remaining"),
            reset_at=rate.get("resetAt"),
        )
        if state.remaining is not None and state.remaining <= self.settings.github_rate_limit_reserve:
            warnings.append("GitHub rate-limit reserve reached; stop before another request.")
        return DiscoveryPage(
            candidates=candidates,
            next_cursor=cursor if has_more else None,
            has_more=has_more,
            reported_total=search.get("repositoryCount"),
            rate_limit=state,
            warnings=warnings,
        )

    def refresh(self, external_id: str) -> Candidate | None:
        token = self.settings.github_token.strip()
        if not token or token.lower() in {"changeme", "your_token", "github_token"}:
            raise AuthenticationError("GITHUB_TOKEN is required for live discovery.")
        query = """query RefreshRepository($nodeId: ID!) {
          node(id: $nodeId) {
            ... on Repository {
              id name nameWithOwner description url homepageUrl stargazerCount forkCount
              createdAt updatedAt pushedAt isArchived isFork isPrivate
              primaryLanguage { name } licenseInfo { spdxId }
              repositoryTopics(first: 15) { nodes { topic { name } } }
              defaultBranchRef { name target { oid } }
            }
          }
          rateLimit { cost remaining resetAt }
        }"""
        data = self._post({"query": query, "variables": {"nodeId": external_id}}, token)
        node = data.get("node")
        if node is None or not isinstance(node, dict):
            return None
        if node.get("isPrivate") is not True and node.get("isPrivate") is not False:
            raise MalformedResponseError("GitHub refresh response omitted repository visibility.")
        try:
            return self._candidate(node, "refresh-by-id")
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise MalformedResponseError("GitHub returned an invalid repository during refresh.") from exc

    @staticmethod
    def _candidate(node: dict[str, Any], query: str) -> Candidate:
        default_branch = node.get("defaultBranchRef") or {}
        target = default_branch.get("target") or {}
        language = node.get("primaryLanguage") or {}
        license_data = node.get("licenseInfo") or {}
        topic_nodes = (node.get("repositoryTopics") or {}).get("nodes") or []
        topics = [
            item.get("topic", {}).get("name")
            for item in topic_nodes
            if isinstance(item, dict) and (item.get("topic") or {}).get("name")
        ][:15]
        metadata = {
            "name": node["name"],
            "name_with_owner": node["nameWithOwner"],
            "description": node.get("description"),
            "canonical_url": node.get("url"),
            "homepage_url": node.get("homepageUrl"),
            "stars": node.get("stargazerCount", 0),
            "forks": node.get("forkCount", 0),
            "language": language.get("name"),
            "license_spdx_id": license_data.get("spdxId"),
            "topics": topics,
            "github_created_at": node.get("createdAt"),
            "github_updated_at": node.get("updatedAt"),
            "github_pushed_at": node.get("pushedAt"),
            "is_archived": bool(node.get("isArchived", False)),
            "is_fork": bool(node.get("isFork", False)),
            "is_private": bool(node.get("isPrivate", True)),
            "default_branch": default_branch.get("name"),
            "head_sha": target.get("oid"),
        }
        observed_at = datetime.now(timezone.utc).isoformat()
        return Candidate(
            source="github",
            kind="repository",
            external_id=node["id"],
            canonical_url=node.get("url"),
            observed_at=observed_at,
            metadata=metadata,
            evidence={
                "query": query[:256],
                "repository_node_id": node["id"],
                "observed_fields": ["nameWithOwner", "url", "stargazerCount", "forkCount"],
            },
            provider_version="github-graphql-v1",
        )

    @staticmethod
    def _rate_limit_delay(response: httpx.Response) -> float | None:
        retry_after = response.headers.get("retry-after")
        if retry_after:
            try:
                return max(0.0, float(retry_after))
            except ValueError:
                try:
                    parsed = parsedate_to_datetime(retry_after)
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    return max(0.0, (parsed - datetime.now(timezone.utc)).total_seconds())
                except (TypeError, ValueError, OverflowError):
                    pass
        reset_header = response.headers.get("x-ratelimit-reset")
        if reset_header:
            try:
                return max(0.0, float(reset_header) - time.time())
            except ValueError:
                return None
        return None

    def _post(self, payload: dict[str, Any], token: str) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        for attempt in range(self.attempts):
            try:
                response = self.client.post(self.settings.github_graphql_url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                if attempt + 1 == self.attempts:
                    raise TransientSourceError("GitHub request timed out after bounded retries.") from exc
                self.sleep_fn(min(0.25 * (2**attempt) + random.random() * 0.1, 1.0))
                continue
            except httpx.TransportError as exc:
                if attempt + 1 == self.attempts:
                    raise TransientSourceError("GitHub transport failed after bounded retries.") from exc
                self.sleep_fn(min(0.25 * (2**attempt) + random.random() * 0.1, 1.0))
                continue

            if response.status_code == 401:
                raise AuthenticationError("GitHub rejected the configured token.")
            if response.status_code in {403, 429}:
                message = response.text[:1000].lower()
                if response.status_code == 429 or "rate limit" in message or response.headers.get("x-ratelimit-remaining") == "0":
                    delay = self._rate_limit_delay(response)
                    reset_at = response.headers.get("x-ratelimit-reset")
                    if delay is not None and attempt + 1 < self.attempts and delay <= 1:
                        self.sleep_fn(delay)
                        continue
                    raise RateLimitError(
                        "GitHub rate limit reached; checkpoint and retry in a later run.",
                        retry_after_seconds=delay,
                        reset_at=reset_at,
                    )
                raise AuthenticationError("GitHub denied access for the configured token.")
            if response.status_code >= 500:
                if attempt + 1 == self.attempts:
                    raise TransientSourceError(f"GitHub returned HTTP {response.status_code} after bounded retries.")
                self.sleep_fn(min(0.25 * (2**attempt) + random.random() * 0.1, 1.0))
                continue
            if response.status_code >= 400:
                raise PermanentSourceError(f"GitHub rejected the query with HTTP {response.status_code}.")
            try:
                result = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                raise MalformedResponseError("GitHub returned invalid JSON.") from exc
            if not isinstance(result, dict):
                raise MalformedResponseError("GitHub response root was not an object.")
            if result.get("errors"):
                errors = result["errors"]
                message = " ".join(
                    str(item.get("message", "")) for item in errors if isinstance(item, dict)
                ).lower()
                if "rate limit" in message or "secondary rate" in message:
                    raise RateLimitError(
                        "GitHub GraphQL rate limit reached.",
                        reset_at=response.headers.get("x-ratelimit-reset"),
                    )
                raise PermanentSourceError("GitHub returned GraphQL errors for the requested query.")
            data = result.get("data")
            if not isinstance(data, dict):
                raise MalformedResponseError("GitHub response did not contain object data.")
            return data
        raise TransientSourceError("GitHub request did not complete.")
