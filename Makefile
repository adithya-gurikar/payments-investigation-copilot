PYTHON ?= python3.12
VENV := .venv
BIN := $(VENV)/bin

.PHONY: setup up down reset-db download inspect test

setup:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -r requirements.txt

up:
	docker compose up -d --wait

down:
	docker compose down

# Deletes all database contents, then re-runs sql/init
reset-db:
	docker compose down --volumes
	docker compose up -d --wait

download:
	$(BIN)/python scripts/download_data.py

inspect:
	$(BIN)/python scripts/inspect_data.py

test:
	$(BIN)/pytest
