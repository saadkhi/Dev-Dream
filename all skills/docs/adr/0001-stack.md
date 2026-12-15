# ADR 0001: Phase 1 stack
- Status: accepted for Phase 1.
- Decision: FastAPI with synchronous SQLAlchemy 2, Alembic and psycopg 3; PostgreSQL 16; Next.js App Router with TypeScript; Docker Compose for local services.
- Reasons: aligns to the manifesto, keeps network collection out of async API handlers, and provides one durable source of truth.
- Consequences: live discovery needs an authorized GitHub token. PostgreSQL migrations and a disposable database are required for integration checks. Redis, workers, skill parsing, MCP registry ingestion, and public writes are deferred.
- Versions: Python 3.12.16, PostgreSQL 16.16, Node 24.23.0, Next.js 16.4.6 and React 19.3.0. Direct Python pins are recorded; complete transitive lockfiles remain a release blocker.
