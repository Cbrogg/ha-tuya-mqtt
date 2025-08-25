.PHONY: help install install-dev test lint format type-check clean build run-cli

help: ## Показать справку
	@echo "Tuya Local MQTT Bridge - Makefile"
	@echo ""
	@echo "Доступные команды:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Установить зависимости
	pip install -e .

install-dev: ## Установить зависимости для разработки
	pip install -e ".[dev]"

test: ## Запустить тесты
	pytest tests/ -v --cov=tuya_bridge --cov-report=term-missing

test-fast: ## Запустить тесты быстро (без покрытия)
	pytest tests/ -v

lint: ## Проверить код линтером
	ruff check .

format: ## Отформатировать код
	black .
	ruff check --fix .

type-check: ## Проверить типы
	mypy .

check: lint type-check test ## Выполнить все проверки

clean: ## Очистить временные файлы
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".coverage" -delete
	find . -type d -name "htmlcov" -exec rm -rf {} +

build: ## Собрать пакет
	python -m build

run-cli: ## Запустить CLI с помощью
	@echo "Доступные команды:"
	@echo "  tuya-poc scan --ip 192.168.1.100 --local-key YOUR_KEY"
	@echo "  tuya-poc get --id DEVICE_ID --ip IP --local-key KEY"
	@echo "  tuya-poc set --id DEVICE_ID --ip IP --local-key KEY --dpid 1 --value true"
	@echo "  tuya-poc test --id DEVICE_ID --ip IP --local-key KEY --count 100"

dev-setup: install-dev format ## Настройка окружения для разработки
	@echo "✅ Окружение для разработки настроено!"

ci: check ## Запустить все проверки для CI
	@echo "✅ Все проверки пройдены!"

.DEFAULT_GOAL := help
