# ============================
# Project Configuration
# ============================

APP_NAME := fastapi-pipecat-ray
PYTHON := python3.12
VENV := .venv
SERVER := main.py

# ============================
# Default Target
# ============================

.DEFAULT_GOAL := help

# ============================
# Help
# ============================

help:
	@echo ""
	@echo "Available commands:"
	@echo "  make install        Create venv and install dependencies"
	@echo "  make sync           Sync dependencies from uv.lock"
	@echo "  make run            Run the FastAPI server"
	@echo "  make format         Format the code"
	@echo "  make lint           Lint the code"
	@echo ""

# ============================
# uv / Python
# ============================

install:
	uv venv
	uv sync

sync:
	uv sync

run:
	#uv run --active $(SERVER)
	exec /app/.venv/bin/python $(SERVER)
lint:
	uv run ruff check --fix .

format:
	uv run ruff format .
