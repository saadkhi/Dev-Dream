# Phase 1 progress

Phase: 1 — Core Directory
Status: BLOCKED

## Requirement status

| ID | Implementation | Verification / remaining work |
|---|---|---|
| 1.01 | Scaffold, Compose, configuration, setup docs, and frontend lockfile are present. | Backend lockfile pins direct dependencies only; transitive resolution and Compose startup are unverified. |
| 1.02 | SQLAlchemy models and `0001_initial_schema` migration are present. | Migration and downgrade/upgrade were not run against PostgreSQL. |
| 1.03 | Typed GitHub GraphQL adapter, public-only filter, bounded retries, and fixtures are present. | Backend tests were not run. |
| 1.04 | Transactional ingestion, deduplication, provenance, review queue, snapshots, and discovery audit are implemented. | PostgreSQL and failure/recovery behavior are unverified. |
| 1.05 | Typed `/api/v1` list, detail, and category routes plus FTS search are implemented. | No backend runtime or database was available for HTTP checks. |
| 1.06 | Homepage, repository list/detail, filters, and loading/empty/error/not-found states are implemented. | Production build and TypeScript checks pass; live API/UI smoke test is unverified. |
| 1.07 | CI workflow and backend/frontend test suites are authored; frontend checks pass locally. | Python tests, Ruff, CI, accessibility keyboard checks, and database tests were not run. |
| 1.08 | Deterministic query partitioning and resumable shard checkpoints are implemented. | Backend tests and real cap behavior were not run. |
| 1.09 | Daily star snapshots and on-demand refresh, including hiding a repository observed as private, are implemented. | PostgreSQL and live refresh behavior were not run. |
| 1.10 | Seed taxonomy, deterministic rule mapping, indexes, and FTS are implemented. | Seed repeatability and PostgreSQL search performance/tests are unverified. |
| 1.11 | Not implemented; this is optional Phase 1 scope. | Deferred by design. |

No requirement has passed the full Phase 1 gate. The frontend checks are green, but the backend, database, CI, and live-source portions remain unverified.

## Architecture decisions and deviations

- PostgreSQL is the canonical store. Alembic manages schema; app startup does not create tables.
- GitHub GraphQL responses become strict Pydantic candidates. Only explicitly public repositories with canonical HTTPS GitHub URLs are accepted.
- Repository node IDs, not owner/name, identify records. Writes preserve newer observations and use daily snapshot upserts.
- Search uses PostgreSQL full-text search and parameterized SQLAlchemy filters. API read routes do not call GitHub.
- The frontend is server rendered and displays only database-backed counts and repository data. No trending or synthetic production records are shown.
- ESLint uses its supported v10 flat configuration with the Next.js plugin. The Next.js compatibility config's bundled plugins did not declare ESLint 10 peer compatibility, so the project uses the Next plugin and TypeScript ESLint configs directly.
- The backend requirements file is explicitly a direct-dependency pin list, not a complete transitive lock. A Python 3.12 environment is needed to resolve and validate the full lock.
- The workspace is not a Git repository, so no Git diff or baseline user-change check is available.

## Files created or modified

- Root: `AGENTS.md`, `.env.example`, `.gitignore`, `compose.yaml`, `Makefile`, `README.md`.
- CI and docs: `.github/workflows/ci.yml`, `docs/MANIFESTO.md`, `docs/ARCHITECTURE.md`, `docs/PROGRESS.md`, `docs/adr/0001-stack.md`.
- Backend: `backend/Dockerfile`, `backend/alembic.ini`, `backend/pyproject.toml`, `backend/requirements.lock`, `backend/migrations/**`, `backend/app/**`, and `backend/tests/**`.
- Frontend: `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/eslint.config.mjs`, `frontend/tsconfig.json`, `frontend/next.config.ts`, `frontend/vitest.config.ts`, `frontend/next-env.d.ts`, `frontend/app/**`, `frontend/components/**`, `frontend/lib/**`, `frontend/public/robots.txt`, and `frontend/tests/**`.
- The supplied root manifesto was retained and copied to `docs/MANIFESTO.md`; SHA-256 hashes match.
- `frontend/tsconfig.json` was updated by Next.js build to include `.next/dev/types/**/*.ts`. Generated build output and `node_modules` are ignored.

## Database migrations applied

No. Docker and PostgreSQL are unavailable in this environment.

## Commands run and exit codes

Frontend checks used Node.js `v26.13.0` and npm `11.20.0` (the Docker/CI baseline is Node 24):

| Command | Exit | Result |
|---|---:|---|
| `npm install --ignore-scripts --no-audit --no-fund` | 0 | Resolved and wrote the frontend lockfile; registry access was approved. |
| `npm ci --ignore-scripts --offline --no-audit --no-fund` | 0 | Clean offline install from the final lockfile. |
| `npm test` | 0 | 5 Vitest tests passed. The final run used the approved workspace-parent access needed by Vitest's config loader. |
| `npm run lint` | 0 | ESLint 10 flat config passed with no warnings. |
| `npm run typecheck` | 0 | `tsc --noEmit` passed. |
| `npm run build` | 0 | Next.js production build passed. |
| `npm ls eslint @eslint/js @next/eslint-plugin-next typescript-eslint` | 0 | Final ESLint dependency tree has no invalid peer dependencies. |
| `node --version` / `npm --version` | 0 | `v26.13.0` / `11.20.0`. |
| `git status --short --branch` | 1 | Workspace is not a Git repository. |

The first offline lockfile attempt failed with npm `ENOTCACHED`; registry access then succeeded. Initial lint and test attempts exposed configuration and sandbox-loader issues; the flat config was corrected and Vitest passed with the required access. An intermediate ESLint 10 install through `eslint-config-next` had invalid plugin peer dependencies; that config was replaced with direct ESLint 10-compatible flat configs and the final dependency tree check passed.

## Unit / integration / E2E test outcomes

- Frontend unit tests: PASS (5 tests).
- Frontend lint, TypeScript, and production build: PASS.
- Backend unit tests and Ruff: NOT RUN; Python/Pytest/Ruff are unavailable.
- PostgreSQL integration tests, migrations, seeds, and API readiness/list/detail checks: NOT RUN; Docker/PostgreSQL are unavailable.
- E2E/browser smoke and keyboard navigation checks: NOT RUN.

## Live API verification

BLOCKED. No authorized GitHub token was supplied, so no live query, persistence proof, or repeat-ingestion deduplication check was performed. Fixtures are synthetic and are never seeded into production data.

## Security checks and unresolved risks

- `.env` and generated artifacts are ignored; `.env.example` contains only local development values.
- Database port is not published; frontend and API ports bind to localhost. `API_INTERNAL_URL` stays server-side.
- API requests are read-only; candidate URLs are constrained to HTTPS `github.com` repository paths. The GitHub endpoint must be exactly `https://api.github.com/graphql`.
- Private repositories are skipped during discovery. A refresh that confirms a repository is private hides its directory resource without storing its private candidate fields.
- React renders provider metadata as escaped text; source links are checked before rendering. No repository content is executed or mirrored.
- Backend tests, database constraints, dependency scans, and a live secret-leak check remain unverified. The backend transitive dependency lock is incomplete.

## Known limitations and budget usage

- GitHub search is bounded, mutable, and not an exhaustive coverage claim. Topic lists are limited to 15; stars indicate popularity only.
- Category assignment is deterministic rule matching, not a quality or safety score.
- There is no authorized token, Python 3.12 runtime, Docker Compose, PostgreSQL server, or GNU Make available in the current environment.
- No Phase 2 work was started.

## Reproduction steps

1. Install Python 3.12 and Docker Compose v2; complete a transitive, reproducible backend lock and install the pinned development dependencies.
2. Copy `.env.example` to `.env`, then run `docker compose up -d --build`.
3. Run `docker compose run --rm backend alembic upgrade head` and `docker compose run --rm backend python -m app.cli seed`.
4. Run backend unit/integration tests and Ruff, then check `http://localhost:8000/health/ready`, repository API routes, and the UI at `http://localhost:3000`.
5. For live verification only, configure an authorized public-read GitHub token locally, run one bounded query, inspect persisted provenance/API/UI output, and repeat it to verify deduplication.

## Next phase prerequisites

Resolve the backend lock, run migrations and all backend/database tests, run CI on its pinned Python 3.12 and Node 24 runtimes, complete the authorized live smoke test, and resolve all P0/P1 failures. Stop here until the Phase 1 gate passes and the project owner explicitly approves Phase 2.
