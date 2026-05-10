.PHONY: install dev test lint format clean docker-build docker-run help

# Default target
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies (including dev)
	uv sync --all-groups

dev: ## Run the development server with hot reload
	uv run uvicorn vm_manager.main:app --reload --host 0.0.0.0 --port 8000

test: ## Run the full test suite
	uv run pytest tests/ -v --tb=short

test-cov: ## Run tests with coverage report
	uv run pytest tests/ -v --tb=short --cov=src/vm_manager --cov-report=term-missing

lint: ## Run linting (ruff check + mypy)
	uv run ruff check src/ tests/
	uv run mypy src/ --ignore-missing-imports

format: ## Format code with ruff
	uv run ruff format src/ tests/
	uv run ruff check --fix src/ tests/

docker-build: ## Build the Docker image
	docker build -t vm-manager:latest .

docker-run: ## Run the app in Docker
	docker run -p 8000:8000 --env-file .env.example vm-manager:latest

docker-compose-up: ## Start all services via docker-compose
	docker compose up --build -d

docker-compose-down: ## Stop all docker-compose services
	docker compose down

clean: ## Remove build artifacts and caches
	rm -rf .venv/ .pytest_cache/ .mypy_cache/ .ruff_cache/
	rm -rf dist/ build/ *.egg-info/
	rm -f *.db
	find . -type d -name __pycache__ -exec rm -rf {} +
