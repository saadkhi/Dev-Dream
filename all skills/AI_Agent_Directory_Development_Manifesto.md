# AI Agent Directory — Technical Development Manifesto

Version 1.0 | Implementation scope: Phase 1 only until explicitly approved | Date: 2026-12-09

## 0. Instructions to the coding agent

You are the senior full-stack engineer responsible for building a maintainable, source-backed AI agent resource directory. Read this entire manifest before editing any files. Treat it as the project specification, not as permission to implement all phases at once.

- Inspect the existing working tree, repository instructions, dependencies and Git status first. Preserve existing user changes. Never reset, delete, overwrite or commit user work without authorization.
- If the workspace is empty, scaffold it as described below. Otherwise adapt the structure without replacing working code.
- Implement **Phase 1 only**. Phases 2–5 are future requirements and architectural context. Do not install future-phase dependencies or create fake implementations.
- P0 = mandatory / blocking; P1 = required after P0; P2 = optional and must not block release. A phase gate requires all P0/P1 criteria unless explicitly waived by the project owner.
- Work in small vertical slices: schema → collector → validation → persistence → API → UI → tests. Run relevant tests after each slice.
- Do not fabricate API results, stars, compatibility, security claims or live test success. Mocked fixtures must be explicitly identified and excluded from production data.
- Use only authorized credentials and public sources. Never ask for credentials to be committed. If external credentials are unavailable, complete offline tests and report the live integration as NOT VERIFIED. Do not mark its gate passed.
- Record decisions, blockers, assumptions, changed files, exact commands, exit codes and test results in `docs/PROGRESS.md`. Stop at the Phase 1 gate and report PASS/FAIL/BLOCKED; do not start Phase 2 without explicit approval.

## 1. Product scope

Create a continuously maintained directory of repositories, individual agent skills, MCP servers, agent plugins, coding/developer tools and web automation services for Claude Code, Codex and other agents. The directory must distinguish parent repositories from individual installable resources and distinguish repository popularity from tool/skill quality. Commercial products may have no GitHub repository.

Public sections: `/`, `/explore`, `/repositories`, `/repositories/[slug]`, `/skills`, `/skills/[slug]`, `/mcp`, `/automation`, `/automation/[slug]`, `/agents/[slug]`, `/categories/[slug]`, `/trending`, `/new`, `/compare`, `/guides`, `/submit`, `/admin`. Only the homepage, repository directory/detail and search/filter views are required in Phase 1. Hide unfinished navigation rather than publish empty or misleading pages.

Non-goals for MVP: executing third-party code, installing skills on a user's machine, running arbitrary MCP servers, a marketplace, billing, user accounts, vector search, multi-tenant infrastructure and autonomous LLM-driven publication. They require separate decisions.

## 2. Non-negotiable architectural constraints

### 2.1 Stack and deployment

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, psycopg 3 and httpx. Use synchronous DB sessions and a synchronous ingestion CLI in Phase 1 for simplicity; do not mix blocking I/O into async handlers.
- Frontend: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui where useful. Use a supported stable Next.js release, Node LTS compatible with it, and a lockfile. Server-render detail and index pages where appropriate.
- PostgreSQL 16 or a supported compatible major version is the sole source of truth. Use built-in full-text search and SQL indexes first. Redis, Celery and Celery Beat enter in Phase 3. No microservices, Elasticsearch, vector DB or LLM requirement for Phase 1.
- Docker Compose for local deployment; separate `db`, `backend`, `frontend` services plus explicit migration and ingestion commands. Worker and scheduler services are added in Phase 3. Pin tested dependency versions; record versions and commit lockfiles. Do not silently upgrade major versions.
- REST API version prefix `/api/v1`. Generate OpenAPI schema; use documented typed request/response models. Consistent error format, bounded pagination and explicit nullability. No direct browser access to DB or source tokens.
- Use UTC for persisted timestamps, structured logs, environment-based configuration and separate development/testing/production configuration. No hard-coded secrets.

### 2.2 Component boundaries

```mermaid
flowchart LR
  G[GitHub GraphQL] --> A[Collector adapters]
  R[GitHub REST / MCP Registry] --> A
  T[TinyFish / official docs] --> A
  A --> N[Normalize candidates]
  N --> V[Security and schema validation]
  V --> D[Deduplicate and classify]
  D --> P[(PostgreSQL)]
  V --> Q[Review / rejection records]
  P --> API[FastAPI read API]
  API --> UI[Next.js directory]
  S[CLI / later scheduler] --> A
```

Collectors do not publish, write to the database or rank resources. They return typed observations plus source metadata. The ingestion service owns transaction boundaries, validation, persistence, deduplication and metrics. API routes delegate to services, not provider clients. UI never calls external provider APIs with private credentials.

### 2.3 Adapter contract

Create a protocol/abstract base class under `backend/app/collectors/base.py` with typed, versioned models under `schemas/ingestion.py`. Define `SourceAdapter.discover(request: DiscoveryRequest) -> DiscoveryPage` and `SourceAdapter.refresh(external_id: str) -> Candidate | None` (refresh may be unsupported initially, signaled explicitly). `DiscoveryRequest` holds query, cursor and bounded page size; `DiscoveryPage` holds candidates, next cursor, has_more, reported total, rate-limit state and warnings. `Candidate` holds source, kind, stable external ID, canonical URL, observed_at, typed metadata, optional content hash, source evidence and provider response version. Model transient/rate-limit, authentication, permanent and malformed-response errors separately. The common ingestion service processes one page at a time. Do not leak provider-specific payload structures into public API models.

Create only the GitHub GraphQL adapter now. Future adapters implement the same contract, with content retrieval as a separate capability when needed. Add contract tests using fixtures; no real network in default tests.

### 2.4 Security and publishing policy

Treat repositories, docs, manifests, URLs, Markdown and provider responses as untrusted input. Validate schema, lengths, URL scheme/host, resource identity and type; sanitize rendered Markdown/HTML and escape text. Do not follow arbitrary candidate URLs in Phase 1. For later generic fetchers, use outbound allowlists where possible, block private/link-local/loopback/reserved addresses and metadata endpoints including IPv6 and redirects, prevent DNS rebinding with validated connections and network egress controls, and cap bytes, time, redirects and decompressed sizes. Do not execute commands or install packages found in scraped content. No remote MCP execution. Parse YAML safely with size/depth/alias limits. Use least-privilege credentials and redact headers, tokens, query secrets and sensitive payloads from logs. Never expose raw untrusted HTML.

Publication states: `pending`, `published`, `rejected`, `hidden`. Verification states: `unverified`, `source_verified`, `official_verified` (requires ownership evidence). Static scan status is independent (`not_scanned`, `passed`, `flagged`, `error`). Metadata verification never implies safety. Publish valid public GitHub repository metadata automatically in Phase 1; quarantine malformed, suspicious or conflicting records. Future third-party claims require provenance or human review. Unknown values stay null. Retain source URLs and observation timestamps. Respect license, terms, robots policies where applicable, and copyright; link to original documentation rather than mirror it indiscriminately.

## 3. Repository scaffold — Phase 1

Create the following baseline (adapt existing files if present):

```text
agent-directory/
  AGENTS.md
  README.md
  .env.example
  .gitignore
  compose.yaml
  Makefile
  .github/workflows/ci.yml
  docs/
    MANIFESTO.md
    ARCHITECTURE.md
    PROGRESS.md
    adr/0001-stack.md
  backend/
    Dockerfile
    pyproject.toml
    requirements.lock              # or equivalent chosen lockfile
    alembic.ini
    migrations/
      env.py
      versions/
    app/
      __init__.py
      main.py
      config.py
      database.py
      cli.py
      api/v1/
        router.py
        repositories.py
        categories.py
      collectors/
        base.py
        github_graphql.py
        queries/discover_repositories.graphql
      schemas/
        ingestion.py
        repositories.py
      models/
        base.py
        resource.py
        repository.py
        taxonomy.py
        ingestion.py
      services/
        ingestion.py
        repository_service.py
        classification.py
        validation.py
        search.py
      seed/
        categories.json
        discovery_queries.json
    tests/
      unit/
      integration/
      fixtures/github/
  frontend/
    Dockerfile
    package.json
    package-lock.json             # or equivalent chosen lockfile
    app/
      layout.tsx
      page.tsx
      repositories/page.tsx
      repositories/[slug]/page.tsx
      loading.tsx
      error.tsx
    components/
    lib/api.ts
    tests/
```

`AGENTS.md` must be a short operational guide pointing to `docs/MANIFESTO.md`: scope, coding conventions, commands, security rules and stop condition. Keep one authoritative manifest and one progress log. Do not generate placeholder files for unimplemented features. Use a Makefile or documented equivalent wrappers with `make up`, `make migrate`, `make seed`, `make discover`, `make test`, `make lint`, `make build`.

Configuration template (values are examples, never production credentials):

```dotenv
APP_ENV=development
DATABASE_URL=postgresql+psycopg://directory:directory_dev@db:5432/directory
POSTGRES_USER=directory
POSTGRES_PASSWORD=directory_dev
POSTGRES_DB=directory
GITHUB_TOKEN=
GITHUB_GRAPHQL_URL=https://api.github.com/graphql
GITHUB_PAGE_SIZE=50
GITHUB_MAX_PAGES=20
GITHUB_MAX_REQUESTS_PER_RUN=100
GITHUB_MAX_RESULTS_PER_SHARD=1000
GITHUB_RATE_LIMIT_RESERVE=100
GITHUB_HTTP_TIMEOUT_SECONDS=30
API_INTERNAL_URL=http://backend:8000/api/v1
CORS_ALLOWED_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
```

Do not publish the database port by default; local UI/backend ports may be bound to localhost. Fail fast on missing or placeholder tokens for live ingestion, but allow app browsing, migrations and offline tests without tokens. Ensure `.env`, `.venv`, `node_modules`, build output and local dumps are ignored. `API_INTERNAL_URL` is server-only; use Next.js server-side fetch or same-origin proxy for browser requests. Validate config and document local-only credentials. Production rejects development defaults.

## 4. Phase 1 — Core Directory

Goal: a real public repository index from GitHub to PostgreSQL to a searchable website, reproducible from a clean checkout.

### 4.1 Prioritized implementation requirements

| ID | Priority | Requirement | Expected output |
|---|---|---|---|
| 1.01 | P0 | Scaffold, Compose, config and locked dependencies | Reproducible local stack, health checks and setup README |
| 1.02 | P0 | SQLAlchemy models and Alembic migrations | Initial versioned schema with DB-enforced keys and constraints |
| 1.03 | P0 | GitHub adapter and typed ingestion models | Authenticated GraphQL calls, cursor pagination, bounded retries and limits |
| 1.04 | P0 | Validation, upserts and provenance | Idempotent ingestion; duplicate prevention; persistent job audit |
| 1.05 | P0 | Repository API and search | Typed, paginated listing/detail/category endpoints |
| 1.06 | P0 | Frontend directory | Homepage, list, filters, detail, empty/loading/error states |
| 1.07 | P0 | Tests, CI and security baseline | Unit/integration tests, lint, typecheck and build reports |
| 1.08 | P1 | Query partitioning and resumable runs | Detect capped searches; persist shards/checkpoints; report incomplete coverage |
| 1.09 | P1 | Repository star snapshots and refresh | Historical daily observations and on-demand refresh command |
| 1.10 | P1 | Rule-based taxonomy and search performance | Seeded categories, deterministic mapping, indexes and search tests |
| 1.11 | P2 | Additional list views and UI refinements | Recent discovery and update views; no fabricated trends |

### 4.2 Database initialization

Use UUID primary keys for internal entities; GitHub's opaque GraphQL node ID is a unique external key, not the internal primary key. Use `timestamptz` with server defaults for timestamps; migration-managed schema, foreign keys, checks and unique indexes. Use JSONB only for evolving metadata/audit fields, not core searchable attributes. Use text columns and CHECK constraints for extensible resource/status types, or a documented equivalent with migrations.

Initial tables (all P0 except snapshot reporting P1):

| Table | Required fields and invariants |
|---|---|
| repositories | id UUID PK; github_node_id TEXT UNIQUE NOT NULL; name_with_owner TEXT NOT NULL; canonical_url TEXT; homepage_url nullable; description nullable; stars/forks integers nonnegative; language/license nullable; topics text[]; github_created_at, github_updated_at, github_pushed_at nullable; is_archived/is_fork; default_branch nullable; head_sha nullable; first_seen_at, last_seen_at; last_refreshed_at |
| resources | id UUID PK; kind (`repository`, future `skill`, `mcp_server`, `tool`, `plugin`); stable_key TEXT UNIQUE; slug TEXT UNIQUE; name; description nullable; canonical_url; repository_id nullable FK; publication_status; verification_status; static_scan_status; created_at, updated_at, last_verified_at nullable; metadata JSONB |
| categories | id UUID PK; slug UNIQUE; name; parent_id nullable self FK; description nullable |
| resource_categories | resource_id FK + category_id FK composite PK; assignment_method; evidence nullable |
| resource_sources | id UUID PK; resource_id FK; source_type; source_url; external_id; first_seen_at, last_seen_at; evidence JSONB; UNIQUE(resource_id,source_type,external_id) with external_id NOT NULL |
| resource_snapshots | id UUID PK; repository_id FK; observed_date UTC DATE; observed_at; stars and forks nonnegative; UNIQUE(repository_id,observed_date); retain latest observation per day |
| discovery_queries | id UUID PK; source; query_key UNIQUE; query_text; category_id nullable; enabled; priority; created_at; updated_at |
| discovery_jobs | id UUID PK; query_id FK nullable; source; status (queued/running/succeeded/partial/failed); started_at/finished_at; counters JSONB; last_error nullable redacted; configuration JSONB |
| discovery_shards | id UUID PK; job_id FK; shard_key; query_text; cursor nullable; status; page_count; result_count; reported_total nullable; UNIQUE(job_id,shard_key) |
| review_queue | id UUID PK; job_id nullable FK; resource_id nullable FK; candidate_key nullable; reason_code; sanitized evidence JSONB; status; created_at; reviewed_at nullable |

Relationship: one repository may host many resources; for Phase 1 exactly one repository-kind resource per repository, enforced with a partial unique index on `resources(repository_id) WHERE kind='repository'`. Repository resource key `github:repo:<node_id>`. Category assignments are many-to-many. Generate stable slugs from normalized names plus a collision-resistant suffix; retain them on rename. Do not use owner/name as identity. Upsert repository/resource/source/category/snapshot in a transaction with a checkpoint after successful page commit. Prevent older observations overwriting newer metadata. Never delete resources merely because a search stops returning them.

Indexes: publication status/kind; repository stars descending with stable ID tie-breaker; pushed_at; discovery job/shard state; category membership reverse index; GIN search vector for name/description (maintained within ingestion or a generated column). Support `websearch_to_tsquery` or a documented PostgreSQL FTS equivalent; parameterize all queries. Use an explicit stable sort, e.g. stars descending, resource ID ascending. Avoid N+1 queries.

Create Alembic revision `0001_initial_schema`; ensure `alembic upgrade head` works on empty PostgreSQL. Test downgrade/upgrade against a disposable test DB only. Do not call `Base.metadata.create_all()` on application startup. Seed categories and discovery queries idempotently; no fake live repositories. Suggested initial taxonomy: agent skills, MCP servers, coding agents, browser automation, web scraping/search, developer tools, agent frameworks, curated collections, uncategorized. Use topic/name/description rules with explicit evidence; multiple categories allowed, default uncategorized.

### 4.3 Initial GitHub GraphQL integration

Endpoint `POST https://api.github.com/graphql`. Use `Authorization: Bearer <GITHUB_TOKEN>` and a bounded httpx client. Query file `collectors/queries/discover_repositories.graphql`:

```graphql
query DiscoverRepositories($query: String!, $cursor: String, $first: Int!) {
  search(query: $query, type: REPOSITORY, first: $first, after: $cursor) {
    repositoryCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Repository {
        id
        name
        nameWithOwner
        description
        url
        homepageUrl
        stargazerCount
        forkCount
        createdAt
        updatedAt
        pushedAt
        isArchived
        isFork
        isPrivate
        primaryLanguage { name }
        licenseInfo { spdxId }
        repositoryTopics(first: 15) { nodes { topic { name } } }
        defaultBranchRef { name target { oid } }
      }
    }
  }
  rateLimit { cost remaining resetAt }
}
```

Store configurable seed search queries (examples; no coverage claim):

```text
topic:claude-code archived:false is:public
topic:codex archived:false is:public
topic:agent-skills archived:false is:public
topic:mcp-server archived:false is:public
topic:model-context-protocol archived:false is:public
topic:coding-agent archived:false is:public
topic:ai-agents archived:false is:public
topic:browser-automation archived:false is:public
agent-skills in:name,description archived:false is:public
```

The token may expose private repositories: enforce `isPrivate == false` before ingestion even if search qualifiers already restrict visibility. Include zero-star repositories where relevant. Exclude or classify forks deliberately, rather than accidentally counting mirrors as original skills. Never scrape GitHub HTML when API data exists.

Algorithm:

1. Load enabled seed query or bounded operator-supplied query. Create a discovery job and shard. Use max page size 100; default 50. Start with null cursor.
2. Query a page; validate HTTP and GraphQL errors independently (GraphQL can return errors with HTTP 200). Skip null/non-repository nodes safely; treat incomplete responses as retryable or partial, not silent success. Record rate-limit metadata and headers.
3. If reported total exceeds 1,000 (conservative search cap), partition deterministically by disjoint `created:` day ranges; split large date ranges recursively. If a single day still exceeds cap, subdivide with non-overlapping stars ranges. If unsplittable within budget, mark shard partial. Search counts and ordering can change during a run; never claim exhaustive coverage. Do not paginate a known capped shard as if complete.
4. Normalize each candidate, reject private/malformed/invalid URLs, classify, then upsert using DB uniqueness. Record source evidence and UTC star snapshots. Use a page transaction with shard cursor advancement committed only alongside durable writes. Update counters for inserted, updated, skipped, rejected, requests, failures.
5. Follow `endCursor` only if `hasNextPage`; detect missing/repeated cursors and mark partial/error. Honor request/page budgets, rate-limit reserve and reset time. Retry transient network/5xx with bounded exponential backoff + jitter; honor `Retry-After`, rate-limit headers and reset timestamp for 403/429/rate-limit errors. Do not retry invalid tokens or malformed permanent queries. Persist checkpoint and exit partial rather than sleeping indefinitely. Prevent two CLI jobs from running the same query simultaneously using a DB lock (e.g. advisory lock held on a dedicated connection).
6. Mark success only when every shard is exhausted without unresolved errors; otherwise partial/failed. Resume by job ID; replay safe because upserts are idempotent. Invalid/stale cursors may restart shard within budget with deduplication. Periodically rerun overlapping date windows in Phase 3. Use public GitHub node lookups for refresh by ID; reconcile rename/archival/visibility changes without deleting records due to search omissions.

CLI contract (implement via argparse/Typer or equivalent; document exact implementation):

```bash
python -m app.cli seed
python -m app.cli discover --source github --query-key claude-code --max-pages 1
python -m app.cli discover --source github --enabled --max-requests 100
python -m app.cli resume --job-id <uuid>
python -m app.cli refresh --repository-id <uuid>
```

Limitations: Search results are bounded and mutable, topic lists are partial if more than 15 topics, and stars represent repository popularity only. Record these constraints. Do not infer last maintenance from `updatedAt` alone; show push date separately. Null branch/license/language must be supported.

### 4.4 API and frontend contract

| Method/path | Expected behavior |
|---|---|
| GET /health/live | Process alive, no external network dependency |
| GET /health/ready | DB reachable and expected migration state; return 503 otherwise |
| GET /api/v1/repositories | `q`, `category`, `language`, `min_stars`, `include_archived`, `sort`, `page`, `page_size` filters; max page_size 100; default stars DESC with tie-breaker |
| GET /api/v1/repositories/{slug} | Published repository, provenance, metadata and snapshot summary; 404 if absent/hidden |
| GET /api/v1/categories | Seeded hierarchy and published repository counts |

List response: `{items: [...], page: 1, page_size: 20, total: 0, has_next: false}`. Error response: `{error: {code, message, request_id}}` (no stack traces). Use query validation, parameterized statements and explicit response fields. No public mutation or discovery trigger endpoint in Phase 1; authorized CLI only. Default exclude archived repos; allow filter. UI: homepage with real DB counts, repository list with URL-backed filters/sorting, responsive cards/table, repository detail with source link, stars, forks, language/license, last observation and category. Render unknown metadata as unknown, never as zero unless actually zero. Include loading, empty, API error, not-found states. Test keyboard navigation and accessible form labels. Do not show live trending until historical observations exist.

### 4.5 Test and phase gate

- Offline fixtures: 2-page response, duplicates across pages/queries, rename, null fields, null nodes, private repo, GraphQL HTTP 200 errors, 401, 403/429, 5xx, timeout, repeated cursor, rate-limit exhaustion, search cap partitioning and incomplete shard. Tests verify retry budget without actual delays.
- Real PostgreSQL integration tests: clean migrations, seed repeatability, FK/unique/check constraints, transaction rollback, concurrent dedup/upsert, resumable page checkpoint, stale observation, repeated snapshot day, filters and stable order. Use separate disposable DB, never production DB.
- Frontend tests: listing success/empty/error, filters, detail 404, sanitization, production build. CI runs offline, with no external secrets needed. Recommended tooling: pytest, Ruff, TypeScript typecheck, ESLint, and one browser smoke test with Playwright (test tooling only).
- Authorized live smoke test: with a supplied token and user permission, run one small query, prove at least one actual public repository persisted if the provider returns one, inspect source evidence and API/UI, rerun same query and verify no duplicate identities. No token = BLOCKED live gate. Do not claim live data from fixtures.
- Verify `docker compose up -d --build`, migration, seed, health endpoints, list/detail UI, tests, lint and build. Commands below are intended interface; make them real and document deviations.

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.cli seed
docker compose exec backend python -m app.cli discover --source github --query-key claude-code --max-pages 1
curl -fsS http://localhost:8000/health/ready
curl -fsS 'http://localhost:8000/api/v1/repositories?page=1&page_size=20'
make test
make lint
make build
```

Acceptance: P0/P1 tests pass; source and DB records auditable; real repository list is accessible after authorized live ingestion; no duplicates on repeat; no unhandled secret leakage, private repos or untrusted executable content; incomplete searches visible in job status. Report live status separately. Stop and seek Phase 2 approval.

## 5. Phase 2 — Skills & MCP

Goal: index installable artifacts independently of repositories and ingest official MCP registry entries. Depend on Phase 1 gate.

| ID | Priority | Requirement | Expected output |
|---|---|---|---|
| 2.01 | P0 | GitHub REST tree/contents adapter | SHA-pinned bounded file discovery and retrieval |
| 2.02 | P0 | Agent Skills parser and validator | Safe `SKILL.md` frontmatter parsing, per-skill records, validation reports |
| 2.03 | P0 | Resource identities and migrations | skills, mcp_servers, agents, resource_compatibility, resource_versions tables |
| 2.04 | P0 | MCP registry adapter | Paginated official registry ingestion, schema/version handling and evidence |
| 2.05 | P0 | Compatibility and security | Source-backed compatibility labels, static scan flags, quarantine |
| 2.06 | P1 | Incremental re-extraction | Compare head SHA/content hash; mark removed skills only after complete scan |
| 2.07 | P1 | Public skill/MCP pages | Search, filters, detail, source/installation documentation and version info |
| 2.08 | P1 | Tests and cross-source dedup | Fixture-backed registry, skills, malformed YAML, truncated trees, identity conflicts |
| 2.09 | P2 | Plugins, commands and instruction file types | Type-specific adapters and labels; no inference from filenames alone |

Use Git Trees API for file enumeration and Contents/Blobs for bounded retrieval at a pinned commit. Recursive results may be truncated: traverse subtrees within budget; if incomplete do not mark missing skills deleted. Do not clone or execute arbitrary repositories. Detect `**/SKILL.md`; parse standard name/description and optional fields using current Agent Skills spec. Store skill key `github:skill:<node_id>:<normalized-directory-path>` (repo-relative POSIX path, reject traversal). Store versions by content hash and commit evidence; path changes are distinct unless explicitly reconciled. Preserve license evidence (repo license does not always cover every artifact). Detect `AGENTS.md`, `CLAUDE.md`, plugin manifests and MCP config only as candidates; presence alone is not proof of skill or compatibility. Parent stars are displayed as such.

MCP: fetch official registry schema and endpoints at implementation; avoid hard-coding obsolete API versions. Canonical identity is registry server name/namespace with separate version records; GitHub link is optional. Record declared transport/packages/remotes, publisher evidence and last verification. Never connect to discovered remote servers or run packages just to index them. Do not treat a local MCP config as an official registry entry. Reconcile cross-source identities only with strong evidence; unresolved conflicts enter review.

Gate: a fixture repo containing four valid skills produces four individual records plus one repo record; malformed/oversized files quarantined; repeat scan no duplicates; incomplete tree does not tombstone; updated version preserved; registry pagination and dedup work; skill and MCP pages backed by DB; authorized live smoke test documented. Stop for approval.

## 6. Phase 3 — Automated Discovery

Goal: unattended, budgeted, resilient discovery across GitHub, MCP and the web. Depend on Phase 2 gate.

| ID | Priority | Requirement | Expected output |
|---|---|---|---|
| 3.01 | P0 | Redis, Celery and one Celery Beat scheduler | Durable execution workflow with DB job audit, periodic schedule and health |
| 3.02 | P0 | TinyFish adapter | Verified official search/fetch endpoints, typed candidates, pagination and budget controls |
| 3.03 | P0 | URL and source validation | SSRF protections, domain canonicalization, evidence-backed publishing and review |
| 3.04 | P0 | Reliable tasks | Idempotency, retry limits, duplicate-run locks, dead-letter/review workflow and resumable jobs |
| 3.05 | P1 | Trending and refresh | Time-stamped star deltas, refresh intervals, missing-history handling |
| 3.06 | P1 | Admin job/review views | Authenticated status, retry, approval/rejection and audit events |
| 3.07 | P1 | Budget observability | Request/credit counters, hard limits, usage alerts and per-provider disable switch |
| 3.08 | P2 | Extra sources | npm, PyPI, releases, RSS, community feeds, optional LLM classifier |

TinyFish is discovery, not a source of truth. Verify current products, authentication, API payloads, rate limits, pagination and pricing using official docs before integration; do not guess endpoint names or assume unlimited free access. Search for candidate URLs; prefer direct official APIs and HTTP retrieval; use provider fetch or browser agent only when necessary and within explicit budget. Paid automation disabled by default until budget configured. Normalize candidate URLs without dropping meaningful query parameters. Evidence from official sources must support any claim; AI output is untrusted, schema validated and never executes page instructions. Credentials remain server-side. Set per-run/day request caps and monetary ceilings where provider data supports them; when price cannot be determined disable paid calls. Track usage and uncertainty.

Suggested schedule (UTC, configurable): GitHub discovery every 6h; popular repo refresh every 6h; other repo refresh daily/weekly; MCP daily; TinyFish daily; incremental skill scans daily; link validation weekly; ranking computation every 6h. Use one scheduler and database locks; late/duplicate tasks must be safe. Redis is not canonical job history. Set task timeouts, retry/backoff, worker concurrency and queue isolation. Persist job records before acknowledging completed work.

Rankings: popular = stars; weekly trending = observed net change over approximately 7 days using recorded timestamps and defined tolerance, no interpolation or zero-fill of missing history. Daily snapshots can support approximate daily trends; label observation dates, and if 24h exactness is needed add finer snapshots. Separate commercial tools lacking stars; avoid cross-type popularity comparisons. A composite ranking is P2, explainable, versioned and normalized; no fake ratings.

Gate: scheduled jobs execute in staging, survive worker restart and duplicate deliveries without duplicates, honor rate-limit/paid budgets, handle provider failure without corrupting DB; reviews require authentication; unverified external claims not published; trending absent when history missing. Record authorized live TinyFish smoke test or BLOCKED. Stop for approval.

## 7. Phase 4 — Automation Hub

Goal: dedicated, source-backed tool documentation and comparisons. Depend on Phase 3 gate.

| ID | Priority | Requirement | Expected output |
|---|---|---|---|
| 4.01 | P0 | Tool/profile schema | tools, documentation_pages, tool_capabilities, tool_prices, documentation_versions migrations |
| 4.02 | P0 | Verified seed catalog | TinyFish, Browser Use, Firecrawl, Hyperbrowser, Anchor Browser profiles |
| 4.03 | P0 | Documentation ingestion | Official URLs, evidence, retrieval timestamps, content hashes, change detection |
| 4.04 | P0 | Hub UI | `/automation`, detail pages, category navigation, capability/pricing/hosting filters |
| 4.05 | P1 | Integration and comparison | Source-backed examples, differences, alternatives, versioned pricing/limits |
| 4.06 | P1 | Documentation refresh pipeline | Recrawl only changed content; stale badges and approval on sensitive changes |
| 4.07 | P1 | Tests | Claim provenance, missing values, change detection and safe rendering |
| 4.08 | P2 | Expand catalog | Playwright, Puppeteer, Browserbase, Stagehand, Crawl4AI, Tavily, Exa, Apify, n8n, E2B and others |

Taxonomy: browser agents, managed browsers, deterministic automation, crawling/extraction, search/retrieval, monitoring, workflow orchestration, sandbox execution, observability and model gateways. Each profile supports multiple categories. Store official domain/product identifier, homepage/docs/repository links (nullable), capabilities, use cases, API availability, supported SDKs, agent compatibility evidence, open-source/license status, self-hosting, pricing model and verification date. Keep pricing unknown unless verified; record plan/currency/unit/limits/date when available. Cite official source per claim. Installation examples must be reviewed, not executed; distinguish documented commands from tested examples. Summarize in original language and respect licenses/copyright; avoid wholesale doc mirroring. Publish only validated profiles; link to official docs.

Gate: five requested profiles contain verified source-backed fields or explicitly unknown values; filters and comparisons work with null values; changed docs create revisions, unchanged content does not; stale or conflicting pricing flagged; unsafe HTML blocked. Stop for approval.

## 8. Phase 5 — Production

Goal: operationally safe public release. Security is enforced in every phase, not deferred to this phase.

| ID | Priority | Requirement | Expected output |
|---|---|---|---|
| 5.01 | P0 | Deployment and secret management | Production Compose or equivalent, TLS, least privilege, health/readiness, separate environments |
| 5.02 | P0 | Security hardening | Admin auth/RBAC, CSRF where needed, CORS, CSP, rate limiting, dependency and secret scans, SSRF tests |
| 5.03 | P0 | Reliability and recovery | DB backups, verified restore drill, migrations/rollback plan, worker recovery, incident runbook |
| 5.04 | P0 | CI/CD quality gates | Unit/integration/E2E, lint/typecheck/build, scan, staging smoke and approved deployment |
| 5.05 | P1 | Observability | Structured logs, error monitoring, request latency, job failures, rate limits, queue lag and cost alerts |
| 5.06 | P1 | Performance and SEO | Pagination/caching, query plans/load tests, sitemap, canonical URLs, metadata, accessibility checks |
| 5.07 | P1 | Operations and content governance | Admin audit, broken-link reporting, removal/correction workflow, provenance and freshness reporting |
| 5.08 | P2 | Distribution extensions | Public API keys, directory MCP server, semantic search, notifications; separate security review |

Proposed targets, subject to load testing: P95 API listing latency <500 ms at an agreed dataset/load; no unresolved critical/high vulnerabilities unless explicitly risk-accepted; RPO 24h, RTO 4h for initial release; restore drill proven; no secret exposure; WCAG 2.2 AA-oriented checks. Establish real baselines before promising SLA. Do not run expensive stress tests on public services. Avoid auto-deployment from unreviewed branches or destructive migrations without backup/approval.

Gate: staging E2E and deployment smoke pass; backup restore tested; migration plan reviewed; scan findings resolved or documented with approvals; runtime and ingestion alerts actionable; no known blocking issues. Require owner approval before public deployment.

## 9. Definition of done and handoff format (every phase)

Update `docs/PROGRESS.md` with:

```text
Phase: <number/name>
Status: PASS | FAIL | BLOCKED
Completed requirement IDs:
Incomplete IDs and reasons:
Architecture decisions / deviations:
Files created or modified:
Database migrations applied:
Commands run and exit codes:
Unit / integration / E2E test outcomes:
Live API verification (PASS/FAIL/BLOCKED/NOT APPLICABLE):
Security checks and unresolved risks:
Known limitations and budget usage:
Reproduction steps:
Next phase prerequisites:
```

A phase is not complete if tests were skipped, external data was fabricated, essential checks are blocked or features were stubbed. Keep documentation aligned with implementation. Do not commit, push, deploy publicly, purchase credits, or advance to another phase without authorization.

## 10. Official implementation references

Re-check current vendor specs when implementing each adapter; these are documentation entry points, not proof of working credentials or current pricing.

- GitHub GraphQL rate and query limits: https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api
- GitHub GraphQL pagination: https://docs.github.com/en/graphql/guides/using-pagination-in-the-graphql-api
- GitHub search API: https://docs.github.com/en/rest/search/search
- Git Trees: https://docs.github.com/en/rest/git/trees
- Agent Skills: https://agentskills.io/specification
- MCP Registry: https://registry.modelcontextprotocol.io/
- TinyFish: https://docs.tinyfish.ai/
- Browser Use: https://docs.browser-use.com/
- Firecrawl: https://docs.firecrawl.dev/
- Hyperbrowser: https://docs.hyperbrowser.ai/
- Anchor Browser: https://docs.anchorbrowser.io/
- FastAPI: https://fastapi.tiangolo.com/
- Alembic: https://alembic.sqlalchemy.org/
- PostgreSQL: https://www.postgresql.org/docs/

## 11. Immediate execution order

1. Inspect workspace and report assumptions; copy this manifest into `docs/MANIFESTO.md` and create/update `AGENTS.md`.
2. Scaffold Phase 1, initialize Compose and dependencies, and verify startup configuration.
3. Implement models, migration and idempotent seeds; test against disposable PostgreSQL.
4. Implement GitHub GraphQL adapter and offline fixtures; verify pagination, budget, errors and public-only behavior.
5. Implement transaction-safe ingestion, deduplication, classification, shard checkpoints, snapshots and CLI.
6. Implement FastAPI read API and frontend listing/detail pages; run integration tests.
7. Run CI checks and one authorized live GitHub smoke test if a token is available. Report blockers accurately.
8. Produce completion report; STOP. Await explicit approval for Phase 2.
