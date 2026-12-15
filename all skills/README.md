# AI Agent Directory
A source-backed searchable directory of public GitHub repositories related to AI agents. This checkout implements the Phase 1 repository index only; skills, MCP entries, automated web sources, accounts, and execution features are out of scope.

## Local setup
1. Copy .env.example to .env. The included database password is for local development only.
2. Run docker compose up -d --build.
3. Run docker compose run --rm backend alembic upgrade head.
4. Run docker compose run --rm backend python -m app.cli seed.
5. Open http://localhost:3000. The API is at http://localhost:8000/docs.

The database has no published host port. The web and API ports bind to localhost. Use Docker Compose v2, Python 3.12 in the backend image, and Node.js 24 LTS for Next.js 16.

## Discovery
Browsing, migrations, and offline tests do not require GitHub credentials. For live discovery, put an authorized public-read GitHub token in .env and run:
    docker compose run --rm backend python -m app.cli discover --source github --query-key claude-code --max-pages 1
Never commit .env or put credentials in source. Seeded searches are examples and are not exhaustive. Only public repositories are accepted; fixtures are never loaded as production data.

## Commands
    make up
    make migrate
    make seed
    make discover
    make test
    make lint
    make build

On Windows without GNU Make, run the corresponding docker compose commands above. For local frontend checks: cd frontend; npm ci; npm run lint; npm run typecheck; npm run build. Backend development uses Python 3.12 and python -m pip install -e ".[dev]".

## Data and security
GitHub is the evidence source; every repository records its canonical source URL and observation timestamps. Stars describe repository popularity, not quality. No third-party code is fetched or run. API_INTERNAL_URL is server-only. See docs/PROGRESS.md for verification and blockers. Do not proceed to Phase 2 without explicit approval.
