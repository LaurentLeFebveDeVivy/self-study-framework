# Self-study framework. Run "make" or "make help" from the repository root to list the commands.
.DEFAULT_GOAL := help
SHELL := /bin/bash

APP := flashcard_app

# Uses the app's Node without changing the system's default one.
NODE_PREFIX := $(shell brew --prefix node@24 2>/dev/null)
ifneq ($(wildcard $(NODE_PREFIX)/bin/node),)
export PATH := $(NODE_PREFIX)/bin:$(PATH)
endif
# Homebrew's Node trusts Homebrew's CA file by default, which can fail against the npm registry.
export NODE_OPTIONS := --use-bundled-ca
export COREPACK_ENABLE_DOWNLOAD_PROMPT := 0

PNPM := cd $(APP)/frontend && corepack pnpm
BACKEND := cd $(APP)/backend && uv run --quiet
CLI := $(BACKEND) flashcards
DATA_DIR = $${FLASHCARDS_DATA_DIR:-$$HOME/Library/Application Support/Flashcards}

.PHONY: help lint test-lint check check-app \
	setup install dev dev-device build deploy init ingest status url doctor \
	certs firewall-allow phone-setup phone-url phone-ca-serve \
	device devices device-revoke \
	service-install service-uninstall service-restart service-status logs \
	backup backup-install backup-uninstall restore \
	lint-app format typecheck test test-backend test-frontend e2e e2e-report \
	api-types api-check migration icons db-shell clean

help: ## Show this list of commands
	@awk 'BEGIN {FS = ":.*## "} /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0, 5)} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36mmake %-18s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

##@ Content
lint: ## Check the structure of content/ (run after every content change)
	python3 tools/lint.py

test-lint: ## Test the content checker itself
	python3 -m unittest discover -s tools

check: test-lint lint check-app ## Run every check: the content checker and content structure, then the flashcard app

check-app: lint-app typecheck api-check test e2e ## Check the flashcard app: code style, types, tests and browser tests

##@ Set up a Mac (see flashcard_app/README.md)
setup: ## Install all tools and dependencies
	@command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
	brew install uv node@24 mkcert
	cd $(APP)/backend && uv sync
	$(PNPM) install --frozen-lockfile
	$(PNPM) exec playwright install webkit
	@echo "Setup complete. Next: make install, to run the app on this Mac for your phone."

install: build ## Make this Mac serve the app: certificates, background server, firewall and daily backups
	@./$(APP)/scripts/certs.sh
	@./$(APP)/scripts/service.sh install-server
	@./$(APP)/scripts/firewall-allow.sh
	@./$(APP)/scripts/service.sh install-backup
	@./$(APP)/scripts/doctor.sh || true
	@echo "Next: make phone-setup"

##@ Phone
phone-setup: ## Walk through installing the app on an iPhone
	@./$(APP)/scripts/phone-setup.sh

device: ## Pair a device: print a token once and copy it to the clipboard (name=iphone)
	@test -n "$(name)" || { echo "Usage: make device name=iphone"; exit 1; }
	@$(CLI) device add "$(name)"

devices: ## List paired devices
	@$(CLI) device list

device-revoke: ## Stop a device from syncing (name=iphone)
	@test -n "$(name)" || { echo "Usage: make device-revoke name=iphone"; exit 1; }
	@$(CLI) device revoke "$(name)"

phone-url: ## Print the app URL and a QR code for the iPhone camera
	@$(CLI) phone-url

phone-ca-serve: ## Offer the root certificate to the iPhone over Wi-Fi, if AirDrop is unavailable
	@$(CLI) serve-ca

##@ Day to day
ingest: ## Load the decks now and report problems (sync also does this automatically)
	@$(CLI) ingest

deploy: build ## Publish a new version of the app, so the phone offers the update
	@./$(APP)/scripts/service.sh restart-server

status: ## Show the app URL, data location, card counts and deck problems
	@$(CLI) status

doctor: ## Check that everything is set up, and show how to fix what is not
	@./$(APP)/scripts/doctor.sh

logs: ## Follow the logs of the background jobs
	@tail -f "$(DATA_DIR)"/logs/*.log

url: ## Print the app URL
	@echo "https://$$($(CLI) hostname):$${FLASHCARDS_PORT:-8444}"

##@ Server and certificates
build: ## Build the app that the server provides to the phone
	$(PNPM) build

init: ## Create or migrate the database
	$(CLI) init

certs: ## Create the HTTPS certificates (asks for your password once)
	@./$(APP)/scripts/certs.sh

firewall-allow: ## Let the iPhone reach the server through the macOS firewall (uses sudo)
	@./$(APP)/scripts/firewall-allow.sh

service-install: build ## Run the server in the background, starting at login
	@./$(APP)/scripts/service.sh install-server

service-uninstall: ## Remove the background server
	@./$(APP)/scripts/service.sh uninstall-server

service-restart: ## Restart the background server
	@./$(APP)/scripts/service.sh restart-server

service-status: ## Show whether the background jobs are installed
	@./$(APP)/scripts/service.sh status

##@ Backups
backup: ## Back up the study history to the data-backups branch on GitHub now
	$(CLI) backup

backup-install: ## Schedule a daily backup
	@./$(APP)/scripts/service.sh install-backup

backup-uninstall: ## Remove the daily backup schedule
	@./$(APP)/scripts/service.sh uninstall-backup

restore: ## Restore a snapshot while the server is stopped (file=/path/to/flashcards.db)
	@test -n "$(file)" || { echo "Usage: make restore file=/path/to/flashcards.db"; exit 1; }
	$(CLI) restore "$(abspath $(file))"

##@ Development
dev: ## Run the app locally with hot reload, using a separate development database
	@./$(APP)/scripts/dev.sh

dev-device: ## Create a device token for the development database (name=browser)
	@FLASHCARDS_DATA_DIR="$(CURDIR)/$(APP)/.dev-data" $(CLI) device add $(or $(name),browser)

lint-app: ## Check code style in the app's backend and frontend
	$(BACKEND) ruff check .
	$(BACKEND) ruff format --check .
	$(PNPM) lint
	$(PNPM) format:check

format: ## Format and auto-fix the app's code
	$(BACKEND) ruff check --fix .
	$(BACKEND) ruff format .
	$(PNPM) format

typecheck: ## Check types in the backend and frontend
	$(BACKEND) pyright
	$(PNPM) typecheck

test: test-backend test-frontend ## Run all unit and API tests

test-backend: ## Run the backend tests
	$(BACKEND) pytest -q

test-frontend: ## Run the frontend unit tests
	$(PNPM) test

e2e: ## Run the browser tests on an emulated iPhone, with a separate build
	$(PNPM) exec vite build --outDir .e2e-dist --emptyOutDir
	$(PNPM) e2e

e2e-report: ## Open the trace of a failed browser test (trace=path/to/trace.zip)
	@test -n "$(trace)" || { echo "Usage: make e2e-report trace=$(APP)/frontend/test-results/.../trace.zip"; exit 1; }
	$(PNPM) exec playwright show-trace "$(abspath $(trace))"

api-types: ## Regenerate the frontend's API types from the backend
	$(CLI) openapi > ../frontend/openapi.json
	$(PNPM) exec openapi-typescript openapi.json -o src/api/schema.gen.ts

api-check: ## Fail if the frontend's API types have drifted from the backend
	@diff <($(CLI) openapi) $(APP)/frontend/openapi.json >/dev/null \
		|| { echo "API types are out of date. Run: make api-types"; exit 1; }
	@$(PNPM) exec openapi-typescript openapi.json -o src/api/schema.gen.ts --check >/dev/null \
		|| { echo "API types are out of date. Run: make api-types"; exit 1; }
	@echo "API types are up to date."

migration: ## Create a database migration from model changes (m="add a column")
	@test -n "$(m)" || { echo 'Usage: make migration m="add a column"'; exit 1; }
	FLASHCARDS_DATA_DIR="$(CURDIR)/$(APP)/.dev-data" $(BACKEND) alembic revision --autogenerate -m "$(m)"

icons: ## Redraw the app icons
	uv run --quiet --no-project --with pillow $(APP)/scripts/generate_icons.py

db-shell: ## Open a read-only SQL shell on the live database
	@sqlite3 -readonly "$(DATA_DIR)/flashcards.db"

clean: ## Remove build output, test output and development data, but never live data
	rm -rf $(APP)/frontend/dist $(APP)/frontend/.e2e-dist $(APP)/frontend/dev-dist $(APP)/frontend/test-results $(APP)/frontend/playwright-report $(APP)/.dev-data $(APP)/.e2e-data $(APP)/backend/.pytest_cache $(APP)/backend/.hypothesis $(APP)/backend/.ruff_cache
