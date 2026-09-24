.PHONY: help up down logs test seed run-sample lint format typecheck build clean

COMPOSE := docker compose
PYTHON := python3

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

up: ## Start all services via docker-compose
	$(COMPOSE) up -d --build
	@echo "ESSL is starting up..."
	@echo "  API Gateway:  http://localhost:8000"
	@echo "  Graph Service: http://localhost:8001"
	@echo "  Ingestion:    http://localhost:8002"
	@echo "  Simulation:   http://localhost:8003"
	@echo "  Scoring:      http://localhost:8004"
	@echo "  UI:           http://localhost:3000"
	@echo "  Neo4j Browser: http://localhost:7474"
	@echo "  MinIO Console: http://localhost:9001"

down: ## Stop all services
	$(COMPOSE) down

down-clean: ## Stop all services and remove volumes
	$(COMPOSE) down -v

logs: ## Tail logs for all services
	$(COMPOSE) logs -f

logs-%: ## Tail logs for a specific service (e.g., make logs-api-gateway)
	$(COMPOSE) logs -f $*

test: ## Run all unit tests
	$(COMPOSE) run --rm api-gateway pytest /app/tests -v
	$(COMPOSE) run --rm graph-service pytest /app/tests -v
	$(COMPOSE) run --rm ingestion-service pytest /app/tests -v
	$(COMPOSE) run --rm simulation-service pytest /app/tests -v
	$(COMPOSE) run --rm scoring-service pytest /app/tests -v

test-%: ## Run tests for a specific service (e.g., make test-api-gateway)
	$(COMPOSE) run --rm $* pytest /app/tests -v

seed: ## Seed demo data (project, entities, dependencies, signals, scenarios)
	$(COMPOSE) run --rm api-gateway python /app/scripts/seed.py

run-sample: ## Run a sample scenario and print results
	$(COMPOSE) run --rm api-gateway python /app/scripts/run_sample.py

migrate: ## Run Alembic migrations
	$(COMPOSE) run --rm api-gateway alembic -c /app/alembic.ini upgrade head

lint: ## Run ruff linter on all Python code
	ruff check shared/ services/ scripts/

format: ## Format all Python code
	ruff format shared/ services/ scripts/

typecheck: ## Run mypy type checking
	mypy shared/python/ services/*/app/ --ignore-missing-imports

build: ## Build all Docker images
	$(COMPOSE) build

health: ## Check health of all services
	@echo "API Gateway:" && curl -sf http://localhost:8000/health | python3 -m json.tool || echo "DOWN"
	@echo "Graph Service:" && curl -sf http://localhost:8001/health | python3 -m json.tool || echo "DOWN"
	@echo "Ingestion:" && curl -sf http://localhost:8002/health | python3 -m json.tool || echo "DOWN"
	@echo "Simulation:" && curl -sf http://localhost:8003/health | python3 -m json.tool || echo "DOWN"
	@echo "Scoring:" && curl -sf http://localhost:8004/health | python3 -m json.tool || echo "DOWN"

clean: ## Remove build artifacts and caches
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name node_modules -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name dist -exec rm -rf {} + 2>/dev/null || true
