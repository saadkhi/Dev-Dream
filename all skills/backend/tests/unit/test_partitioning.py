from datetime import date

from app.services.partitioning import partition_query


def test_over_cap_query_splits_into_non_overlapping_date_ranges():
    shards = partition_query("topic:agents is:public", today=date(2026, 12, 9))
    assert shards is not None and len(shards) == 2
    assert "created:2008-01-01.." in shards[0][1]
    assert "created:" in shards[1][1]
    assert shards[0][1] != shards[1][1]


def test_one_day_over_cap_query_splits_by_disjoint_star_ranges():
    shards = partition_query("topic:agents created:2026-12-09..2026-12-09", today=date(2026, 12, 9))
    assert shards is not None and len(shards) == 6
    assert shards[0][1].endswith("stars:0..9")
    assert shards[-1][1].endswith("stars:>=100000")


def test_one_day_with_existing_star_range_is_marked_unsplittable():
    assert partition_query(
        "topic:agents created:2026-12-09..2026-12-09 stars:0..9",
        today=date(2026, 12, 9),
    ) is None
