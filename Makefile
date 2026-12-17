.PHONY: dev down logs test lint format seed migrate config

COMPOSE = docker compose -f docker-compose.dev.yml

dev:
	$(COMPOSE) up --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

config:
	$(COMPOSE) config --quiet

test:
	$(COMPOSE) run --rm backend pytest

lint:
	$(COMPOSE) run --rm backend ruff check app tests
	cd storefront && npm run lint
	cd admin && npm run lint

format:
	$(COMPOSE) run --rm backend ruff format app tests

seed:
	$(COMPOSE) run --rm backend python seed.py

migrate:
	$(COMPOSE) run --rm backend alembic -c alembic.ini upgrade head
