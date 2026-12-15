"""initial Phase 1 schema

Revision ID: 0001_initial_schema
Revises:
"""
from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    statements = [
        """CREATE TABLE repositories (
            id UUID PRIMARY KEY,
            github_node_id TEXT NOT NULL UNIQUE,
            name_with_owner TEXT NOT NULL,
            canonical_url TEXT NOT NULL,
            homepage_url TEXT,
            description TEXT,
            stars INTEGER NOT NULL DEFAULT 0 CHECK (stars >= 0),
            forks INTEGER NOT NULL DEFAULT 0 CHECK (forks >= 0),
            language TEXT,
            license_spdx_id TEXT,
            topics TEXT[] NOT NULL DEFAULT '{}',
            github_created_at TIMESTAMPTZ,
            github_updated_at TIMESTAMPTZ,
            github_pushed_at TIMESTAMPTZ,
            is_archived BOOLEAN NOT NULL DEFAULT FALSE,
            is_fork BOOLEAN NOT NULL DEFAULT FALSE,
            default_branch TEXT,
            head_sha TEXT,
            first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_refreshed_at TIMESTAMPTZ,
            search_document TSVECTOR GENERATED ALWAYS AS (
              to_tsvector('english'::regconfig, coalesce(name_with_owner, '') || ' ' || coalesce(description, ''))
            ) STORED
        )""",
        """CREATE TABLE categories (
            id UUID PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            parent_id UUID REFERENCES categories(id) ON DELETE SET NULL,
            description TEXT
        )""",
        """CREATE TABLE resources (
            id UUID PRIMARY KEY,
            kind TEXT NOT NULL CHECK (kind IN ('repository','skill','mcp_server','tool','plugin')),
            stable_key TEXT NOT NULL UNIQUE,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT,
            canonical_url TEXT NOT NULL,
            repository_id UUID REFERENCES repositories(id) ON DELETE SET NULL,
            publication_status TEXT NOT NULL DEFAULT 'published'
              CHECK (publication_status IN ('pending','published','rejected','hidden')),
            verification_status TEXT NOT NULL DEFAULT 'source_verified'
              CHECK (verification_status IN ('unverified','source_verified','official_verified')),
            static_scan_status TEXT NOT NULL DEFAULT 'not_scanned'
              CHECK (static_scan_status IN ('not_scanned','passed','flagged','error')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_verified_at TIMESTAMPTZ,
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb
        )""",
        "CREATE UNIQUE INDEX uq_resources_repository_kind ON resources(repository_id) WHERE kind = 'repository' AND repository_id IS NOT NULL",
        "CREATE INDEX ix_resources_status_kind ON resources(publication_status, kind)",
        """CREATE TABLE resource_categories (
            resource_id UUID NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
            category_id UUID NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
            assignment_method TEXT NOT NULL,
            evidence TEXT,
            PRIMARY KEY(resource_id, category_id)
        )""",
        "CREATE INDEX ix_resource_categories_category ON resource_categories(category_id, resource_id)",
        """CREATE TABLE resource_sources (
            id UUID PRIMARY KEY,
            resource_id UUID NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
            source_type TEXT NOT NULL,
            source_url TEXT NOT NULL,
            external_id TEXT NOT NULL,
            first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
            CONSTRAINT uq_resource_source UNIQUE(resource_id, source_type, external_id)
        )""",
        """CREATE TABLE resource_snapshots (
            id UUID PRIMARY KEY,
            repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
            observed_date DATE NOT NULL,
            observed_at TIMESTAMPTZ NOT NULL,
            stars INTEGER NOT NULL CHECK (stars >= 0),
            forks INTEGER NOT NULL CHECK (forks >= 0),
            CONSTRAINT uq_repo_snapshot_day UNIQUE(repository_id, observed_date)
        )""",
        "CREATE INDEX ix_snapshots_observed_date ON resource_snapshots(observed_date DESC)",
        """CREATE TABLE discovery_queries (
            id UUID PRIMARY KEY,
            source TEXT NOT NULL,
            query_key TEXT NOT NULL UNIQUE,
            query_text TEXT NOT NULL,
            category_id UUID REFERENCES categories(id) ON DELETE SET NULL,
            enabled BOOLEAN NOT NULL DEFAULT TRUE,
            priority INTEGER NOT NULL DEFAULT 100,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )""",
        """CREATE TABLE discovery_jobs (
            id UUID PRIMARY KEY,
            query_id UUID REFERENCES discovery_queries(id) ON DELETE SET NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','partial','failed')),
            started_at TIMESTAMPTZ,
            finished_at TIMESTAMPTZ,
            counters JSONB NOT NULL DEFAULT '{}'::jsonb,
            last_error TEXT,
            configuration JSONB NOT NULL DEFAULT '{}'::jsonb
        )""",
        "CREATE INDEX ix_discovery_jobs_state ON discovery_jobs(status, started_at)",
        """CREATE TABLE discovery_shards (
            id UUID PRIMARY KEY,
            job_id UUID NOT NULL REFERENCES discovery_jobs(id) ON DELETE CASCADE,
            shard_key TEXT NOT NULL,
            query_text TEXT NOT NULL,
            cursor TEXT,
            status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','partial','failed')),
            page_count INTEGER NOT NULL DEFAULT 0 CHECK (page_count >= 0),
            result_count INTEGER NOT NULL DEFAULT 0 CHECK (result_count >= 0),
            reported_total INTEGER CHECK (reported_total IS NULL OR reported_total >= 0),
            CONSTRAINT uq_discovery_shard_key UNIQUE(job_id, shard_key)
        )""",
        "CREATE INDEX ix_discovery_shards_state ON discovery_shards(status, job_id)",
        """CREATE TABLE review_queue (
            id UUID PRIMARY KEY,
            job_id UUID REFERENCES discovery_jobs(id) ON DELETE SET NULL,
            resource_id UUID REFERENCES resources(id) ON DELETE SET NULL,
            candidate_key TEXT,
            reason_code TEXT NOT NULL,
            evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            reviewed_at TIMESTAMPTZ
        )""",
        "CREATE INDEX ix_review_queue_status ON review_queue(status, created_at)",
        "CREATE INDEX ix_repositories_stars_id ON repositories(stars DESC, id)",
        "CREATE INDEX ix_repositories_pushed_at ON repositories(github_pushed_at DESC)",
        "CREATE INDEX ix_repositories_search_document ON repositories USING GIN(search_document)",
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    for table in (
        "review_queue",
        "discovery_shards",
        "discovery_jobs",
        "discovery_queries",
        "resource_snapshots",
        "resource_sources",
        "resource_categories",
        "resources",
        "categories",
        "repositories",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
