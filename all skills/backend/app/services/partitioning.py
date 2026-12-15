import re
from datetime import date, datetime, timedelta, timezone


CREATED_RE = re.compile(r"\bcreated:(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})\b")


def partition_query(query: str, today: date | None = None) -> list[tuple[str, str]] | None:
    """Return non-overlapping query shards for an over-cap GitHub search."""
    today = today or datetime.now(timezone.utc).date()
    created = CREATED_RE.search(query)
    if re.search(r"\bcreated:", query) and not created:
        return None
    if created:
        start, end = date.fromisoformat(created.group(1)), date.fromisoformat(created.group(2))
        base = query[: created.start()] + query[created.end() :]
    else:
        start, end = date(2008, 1, 1), today
        base = query

    if start < end:
        left_end = start + timedelta(days=(end - start).days // 2)
        right_start = left_end + timedelta(days=1)
        parts = [
            ("created-left", f"{base.strip()} created:{start.isoformat()}..{left_end.isoformat()}".strip()),
            ("created-right", f"{base.strip()} created:{right_start.isoformat()}..{end.isoformat()}".strip()),
        ]
        return parts if all(len(query_text) <= 256 for _, query_text in parts) else None

    if re.search(r"\bstars:", query):
        return None
    bands = [(0, 9), (10, 99), (100, 999), (1000, 9999), (10000, 99999)]
    parts = [
        (f"stars-{low}-{high}", f"{query.strip()} stars:{low}..{high}")
        for low, high in bands
    ]
    parts.append(("stars-100000-plus", f"{query.strip()} stars:>=100000"))
    return parts if all(len(query_text) <= 256 for _, query_text in parts) else None
