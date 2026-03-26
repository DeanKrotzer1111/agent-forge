.PHONY: help install dev test lint api dashboard docker-up docker-down clean

PYTHON ?= python3
PIP ?= pip3

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install Python dependencies
	$(PIP) install -r requirements.txt

install-dev: ## Install dev dependencies
	$(PIP) install -r requirements.txt
	$(PIP) install ruff mypy

setup: install ## Full setup including dashboard
	cd dashboard && npm install

test: ## Run tests
	$(PYTHON) -m pytest tests/ -v --tb=short

test-cov: ## Run tests with coverage
	$(PYTHON) -m pytest tests/ -v --cov=src --cov-report=html --cov-report=term

lint: ## Run linter
	ruff check src/ tests/
	ruff format --check src/ tests/

format: ## Auto-format code
	ruff format src/ tests/

typecheck: ## Run type checker
	mypy src/ --ignore-missing-imports

api: ## Start the API server
	uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

dashboard: ## Start the dashboard dev server
	cd dashboard && npm run dev

docker-up: ## Start all services with Docker Compose
	docker compose up --build -d

docker-down: ## Stop all Docker services
	docker compose down

docker-logs: ## Tail Docker logs
	docker compose logs -f

clean: ## Clean build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache htmlcov .coverage dist build *.egg-info
	rm -rf dashboard/node_modules dashboard/dist
