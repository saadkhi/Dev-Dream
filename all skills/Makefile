COMPOSE ?= docker compose

.PHONY: up migrate seed discover test lint build
up:
	$(COMPOSE) up -d --build
migrate:
	$(COMPOSE) run --rm backend alembic upgrade head
seed:
	$(COMPOSE) run --rm backend python -m app.cli seed
discover:
	$(COMPOSE) run --rm backend python -m app.cli discover --source github --enabled --max-requests 100
test:
	$(COMPOSE) run --rm backend pytest
	cd frontend && npm test
lint:
	$(COMPOSE) run --rm backend ruff check app tests
	cd frontend && npm run lint && npm run typecheck
build:
	$(COMPOSE) build
	cd frontend && npm run build
