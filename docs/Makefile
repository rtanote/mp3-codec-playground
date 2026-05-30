.PHONY: help build up down logs shell test test-coverage notebook format lint clean python-shell status install-claude-code

help:
	@echo "Audio Compression Research - Makefile"
	@echo ""
	@echo "Setup & Lifecycle:"
	@echo "  make build              Build Docker image"
	@echo "  make up                 Start development environment"
	@echo "  make down               Stop containers"
	@echo "  make clean              Stop and remove all resources"
	@echo "  make status             Show container status"
	@echo ""
	@echo "Interactive:"
	@echo "  make shell              Open bash shell in container"
	@echo "  make python-shell       Open Python interactive shell"
	@echo "  make notebook           Start Jupyter Lab"
	@echo "  make logs               View container logs (follow mode)"
	@echo ""
	@echo "Development:"
	@echo "  make test               Run unit tests"
	@echo "  make test-coverage      Run tests with coverage report"
	@echo "  make format             Format code (black + isort)"
	@echo "  make lint               Lint code (flake8)"
	@echo ""
	@echo "Quick Start:"
	@echo "  make build && make up && make notebook"
	@echo ""

build:
	docker-compose build
	@echo "✓ Docker image built successfully"

up:
	docker-compose up -d
	@echo "✓ Containers started"
	@echo ""
	@echo "Available services:"
	@echo "  Jupyter Lab → http://localhost:8888"
	@echo ""
	@echo "To see Jupyter Lab token:"
	@echo "  make logs | grep token"

down:
	docker-compose down
	@echo "✓ Containers stopped"

logs:
	docker-compose logs -f audio-compression-dev

shell:
	docker-compose exec audio-compression-dev bash

python-shell:
	docker-compose exec audio-compression-dev python

test:
	docker-compose exec audio-compression-dev pytest tests/ -v --tb=short

test-coverage:
	docker-compose exec audio-compression-dev pytest tests/ -v --cov=src --cov-report=term-missing

notebook:
	docker-compose up -d
	@sleep 2
	@echo "Jupyter Lab is starting..."
	@echo ""
	@echo "Visit: http://localhost:8888"
	@echo ""
	@echo "To get the access token:"
	@echo "  make logs | grep token"

format:
	docker-compose exec audio-compression-dev bash -c "black src/ tests/ && isort src/ tests/"
	@echo "✓ Code formatted"

lint:
	docker-compose exec audio-compression-dev flake8 src/ tests/ --max-line-length=100 --ignore=E203,W503

clean:
	docker-compose down -v
	@echo "✓ Docker resources cleaned"

status:
	docker-compose ps

install-claude-code:
	docker-compose exec audio-compression-dev bash -c "curl -fsSL https://claude.ai/install-cli.sh | bash || echo 'Manual installation may be required'"

# Convenience targets
dev: build up
	@echo "✓ Development environment ready"

dev-notebook: up notebook

full-clean: clean
	docker system prune -a --volumes -f
	@echo "✓ All Docker resources cleaned"

.DEFAULT_GOAL := help
