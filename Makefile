.PHONY: help up down restart logs logs-processing ps health test-processing db-processing clean

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

up: ## Start processing server and its database
	@docker-compose up -d
	@echo "Processing server started:"
	@echo "  Processing Server: http://localhost:8000"

down: ## Stop all containers
	@docker-compose down

restart: ## Restart all containers
	@docker-compose restart

logs: ## Stream logs from all containers
	@docker-compose logs -f

logs-processing: ## Stream Processing Server logs
	@docker-compose logs -f processing-server

ps: ## Show container status
	@docker-compose ps

health: ## Check health of running containers
	@docker-compose ps | grep -E "(Up|healthy)" || echo "Some services are not healthy"

test-processing: ## Run Processing Server tests
	@docker-compose exec processing-server pytest

db-processing: ## Open psql shell on processing database
	@docker-compose exec postgres-processing psql -U postgres -d chatbot_processing

clean: ## Stop containers and remove volumes (WARNING: deletes all data)
	@docker-compose down -v
