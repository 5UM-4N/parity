PG_URL ?= postgresql://postgres@localhost:5432
REDIS_URL ?= redis://localhost:6379
export PG_URL REDIS_URL

.PHONY: setup test cov lint go-test old api worker

setup:
	uv sync --all-extras
	./scripts/fetch-target.sh
	./scripts/setup-db.sh
	uv run parity init

test: go-test
	PARITY_TEST_PG=$(PG_URL) uv run --all-extras pytest -q

cov:
	PARITY_TEST_PG=$(PG_URL) uv run --all-extras pytest -q --cov=parity --cov-report=term
	cd engine && go test -cover ./...

go-test:
	cd engine && go test ./...

lint:
	uv run ruff check parity tests
	cd engine && go vet ./...

old:
	./scripts/run-old.sh

api:
	uv run --extra api uvicorn parity.api.app:default --factory --port 8077

# SimpleWorker skips fork(), which crashes on macOS
worker:
	uv run --extra api rq worker parity --url $(REDIS_URL) --worker-class rq.worker.SimpleWorker
