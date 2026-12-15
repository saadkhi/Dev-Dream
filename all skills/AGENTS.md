# Agent Directory Contributor Guide
This workspace implements Phase 1 only. Read docs/MANIFESTO.md before changing scope.
- Keep typed API contracts under /api/v1 and synchronous SQLAlchemy sessions.
- Preserve unknown values as null; record source evidence and UTC observations.
- Keep collectors side-effect free; validate public repository identity before persistence.
- Never execute repository content, expose tokens, or trust provider payloads or URLs.
- Use migrations for schema changes; never create tables at app startup.
Commands: make up, make migrate, make seed, make discover, make test, make lint, make build.
Complete Phase 1, record checks and blockers in docs/PROGRESS.md, then stop. Do not begin Phase 2 without explicit owner approval.
