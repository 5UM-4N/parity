PG_URL ?= postgresql://postgres@localhost:5432
REDIS_URL ?= redis://localhost:6379
export PG_URL REDIS_URL

.PHONY: setup test cov lint go-test old api worker real demo-gif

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

# real gRPC/WebSocket/SSE servers and real database resets (set PARITY_REAL_* for each store)
real:
	PARITY_REAL=1 PARITY_TEST_PG=$(PG_URL) uv run --all-extras pytest -q -rs tests/e2e/test_real_protocols.py tests/e2e/test_resets_real.py

demo-gif:
	cd scripts/demo-gif && rm -rf f && node rec.cjs
	ffmpeg -loglevel error -y -framerate 10 -i scripts/demo-gif/f/%04d.png -vf "scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=32[p];[b][p]paletteuse=dither=none" -loop 0 docs/img/demo.gif
