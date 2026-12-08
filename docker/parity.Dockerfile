FROM golang:1.26 AS engine
WORKDIR /src
COPY engine/go.mod engine/go.sum ./
RUN go mod download
COPY engine/ ./
RUN CGO_ENABLED=0 go build -o /out/recorder ./cmd/recorder \
 && CGO_ENABLED=0 go build -o /out/replayer ./cmd/replayer

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --extra api --extra agent
COPY parity/ parity/
COPY store/ store/
COPY targets/realworld/reset.sql targets/realworld/reset.sql
COPY targets/realworld/new/ targets/realworld/new/
COPY parity.yaml ./
RUN uv sync --frozen --extra api --extra agent \
 && uv sync --frozen --project targets/realworld/new
COPY --from=engine /out/ .parity/bin/
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8077
CMD ["uvicorn", "parity.api.app:default", "--factory", "--host", "0.0.0.0", "--port", "8077"]
