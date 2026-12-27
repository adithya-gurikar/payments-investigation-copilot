PYTHON ?= python3.12
VENV := .venv
BIN := $(VENV)/bin

.PHONY: setup up down reset-db download inspect etl etl-dry-run test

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

# Loads the whole dataset into the warehouse; safe to re-run
etl:
	$(BIN)/python -m scripts.etl.run_etl

# Cleans 2,000 rows per file without touching the database
etl-dry-run:
	$(BIN)/python -m scripts.etl.run_etl --dry-run --limit 2000

test:
	$(BIN)/pytest
