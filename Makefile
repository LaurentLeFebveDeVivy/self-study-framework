# Self-study framework: run everything from the repository root.

APP_DIR   := flashcard_app
BACKEND   := $(APP_DIR)/backend
FRONTEND  := $(APP_DIR)/frontend
VENV      := $(CURDIR)/$(BACKEND)/.venv
PY        := $(VENV)/bin/python
UVICORN   := $(PY) -m uvicorn
CARDS_DIR := $(CURDIR)/content/flashcards

.PHONY: help lint setup ingest app backend frontend db-reset

help:
	@echo "make lint      - structural checks over content/ (chapters, decks, questions, exercises)"
	@echo "make setup     - one-time install of the flashcard app (python venv + pip + npm)"
	@echo "make ingest    - ingest new/changed flashcards from content/flashcards/ into the DB"
	@echo "make app       - run backend (:8000) + frontend (:5173) together"
	@echo "make backend   - run only the FastAPI backend"
	@echo "make frontend  - run only the Vite dev server"
	@echo "make db-reset  - delete the SQLite DB (cards + all study history!)"

lint:
	python3 tools/lint.py

# Rebuilds the backend venv from scratch (it is derived, git-ignored data) and installs npm deps.
setup:
	rm -rf $(VENV)
	@if python3 -m venv $(VENV) 2>/dev/null; then echo "venv created with python3 -m venv"; \
	elif rm -rf $(VENV) && command -v uv >/dev/null 2>&1; then uv venv --seed $(VENV); \
	elif rm -rf $(VENV) && python3 -m virtualenv $(VENV) 2>/dev/null; then echo "venv created with virtualenv"; \
	else rm -rf $(VENV); echo "Cannot create a venv: install python3-venv (apt) or uv (https://docs.astral.sh/uv/)"; exit 1; fi
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r $(BACKEND)/requirements.txt
	cd $(FRONTEND) && npm install

ingest:
	cd $(BACKEND) && $(PY) -m app.ingest $(CARDS_DIR)

backend:
	cd $(BACKEND) && $(UVICORN) app.main:app --reload --port 8000

frontend:
	cd $(FRONTEND) && npm run dev

# Runs both servers; Ctrl-C stops them together.
app:
	@trap 'kill 0' EXIT INT TERM; \
	( cd $(BACKEND) && $(UVICORN) app.main:app --port 8000 ) & \
	cd $(FRONTEND) && npm run dev

db-reset:
	rm -f $(APP_DIR)/data/flashcards.db
	@echo "Deleted $(APP_DIR)/data/flashcards.db. Run 'make ingest' to rebuild."
