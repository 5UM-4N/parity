# Examples

Small real services used by `tests/e2e/test_real_protocols.py`, built on the standard
libraries people actually use, so Parity is tested against real wire traffic.

| folder | what |
|---|---|
| `grpc/server` | grpc-go health service; `-broken` reports `orders` as NOT_SERVING |
| `grpc/client` | calls `Health/Check` through the recorder, 3 sessions |
| `stream/server` | WebSocket chat echo (coder/websocket) and an SSE progress stream; `-broken` changes both |
| `stream/client` | chats over WebSocket and reads the SSE stream through the recorder |

Run the tests: `PARITY_REAL=1 PARITY_TEST_PG=postgresql://postgres@localhost:5432 uv run pytest tests/e2e/test_real_protocols.py`
