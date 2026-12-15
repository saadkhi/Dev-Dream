import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category
from app.schemas.ingestion import Candidate


RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("agent-skills", ("agent-skill", "agent skill", "agent-skills", "skill.md", "skills collection")),
    ("mcp-servers", ("mcp-server", "mcp server", "model context protocol")),
    ("coding-agents", ("claude-code", "codex", "coding agent", "code agent")),
    ("browser-automation", ("browser-use", "browser automation", "playwright", "browser agent")),
    ("web-scraping-search", ("web scraping", "web crawler", "web search", "firecrawl")),
    ("agent-frameworks", ("agent framework", "agent-framework", "multi-agent", "agent orchestration")),
    ("curated-collections", ("awesome-", "curated list", "collection of")),
    ("developer-tools", ("agent sdk", "developer tool", "toolkit")),
)


def matching_categories(candidate: Candidate, session: Session) -> list[tuple[Category, str]]:
    text = " ".join(
        [candidate.metadata.name_with_owner, candidate.metadata.description or "", *candidate.metadata.topics]
    ).lower()
    matches: list[tuple[Category, str]] = []
    for slug, terms in RULES:
        evidence_terms = [term for term in terms if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text)]
        if evidence_terms:
            category = session.scalar(select(Category).where(Category.slug == slug))
            if category:
                matches.append((category, ", ".join(evidence_terms[:3])))
    if not matches:
        category = session.scalar(select(Category).where(Category.slug == "uncategorized"))
        if category:
            matches.append((category, "no configured topic/name/description rule matched"))
    return matches
