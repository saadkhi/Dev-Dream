# Phase 1 architecture
GitHub GraphQL -> typed candidate adapter -> validation/classification -> transactional ingestion -> PostgreSQL -> FastAPI /api/v1 -> server-rendered Next.js directory.

The adapter returns normalized observations only. Ingestion validates public repository URLs, upserts identities, records provenance and star snapshots, and advances its cursor transactionally. Read routes do not call provider APIs. Search uses PostgreSQL full-text search and parameterized SQLAlchemy expressions.

PostgreSQL is canonical. Alembic owns schema changes; app startup never creates tables. The UI exposes no mutation endpoint and no indexed code is executed. Repository stars are descriptive observations, not quality scores.
