.PHONY: help dev dev-init dev-logs dev-down prod prod-down test clean

help: ## Show this help message
	@echo "Booklib Download Manager - Available Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

dev: ## Start development environment with LocalStack
	docker compose up -d
	@echo "\n✅ Development environment started"
	@echo "API: http://localhost:8000"
	@echo "LocalStack S3: http://localhost:4566"
	@echo "\n⚠️  Don't forget to run 'make dev-init' to initialize LocalStack"

dev-init: ## Initialize LocalStack with test data
	@echo "Initializing LocalStack..."
	docker cp dev/init-localstack.sh booklib_localstack:/tmp/init-localstack.sh
	docker exec booklib_localstack bash /tmp/init-localstack.sh
	@echo "\n✅ LocalStack initialized with test data"

dev-logs: ## Show development logs
	docker compose logs -f

dev-down: ## Stop development environment
	docker compose down
	@echo "✅ Development environment stopped"

prod: ## Start production environment (requires .env file)
	@if [ ! -f .env ]; then \
		echo "❌ Error: .env file not found"; \
		echo "Create .env from .env.example and fill in your credentials"; \
		exit 1; \
	fi
	docker compose -f docker-compose.prod.yml up -d
	@echo "\n✅ Production environment started"

prod-down: ## Stop production environment
	docker compose -f docker-compose.prod.yml down
	@echo "✅ Production environment stopped"

test: ## Run test client
	python3 dev/test_download.py

clean: ## Remove all containers, images, and volumes
	docker compose down -v --rmi local
	@echo "✅ Cleaned up development environment"

rebuild: ## Rebuild and restart development environment
	docker compose down
	docker compose up -d --build
	@echo "✅ Development environment rebuilt"
