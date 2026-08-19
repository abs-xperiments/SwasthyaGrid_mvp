# SwasthyaGrid — common developer commands.
# Requires: uv (Python) and npm (Node 20+).

API := apps/api
WEB := apps/web

.PHONY: install migrate seed api web test lint demo

install:            ## Install API and web dependencies
	cd $(API) && uv sync
	cd $(WEB) && npm install

migrate:            ## Apply database migrations
	cd $(API) && uv run alembic upgrade head

seed:               ## Load the deterministic demo district
	cd $(API) && uv run python scripts_seed.py

api:                ## Run the API on :8000
	cd $(API) && uv run uvicorn app.main:app --reload --port 8000

web:                ## Run the web app on :3000
	cd $(WEB) && npm run dev

test:               ## Run the backend test suite
	cd $(API) && uv run pytest -q

lint:               ## Lint and format
	cd $(API) && uv run ruff check . && uv run ruff format --check .
	cd $(WEB) && npm run lint

demo: migrate seed  ## Prepare a clean demo: migrate + seed
	@echo ""
	@echo "Demo data loaded. Now run 'make api' and 'make web' in two terminals."
