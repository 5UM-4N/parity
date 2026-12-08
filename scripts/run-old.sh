#!/usr/bin/env bash
# Builds and runs the Express target. Env: PG_URL, OLD_DB, OLD_PORT, JWT_SECRET.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$ROOT/targets/realworld/old"
PG_URL="${PG_URL:-postgresql://postgres@localhost:5432}"
export DATABASE_URL="$PG_URL/${OLD_DB:-realworld_old}"
export PORT="${OLD_PORT:-3101}"
export JWT_SECRET="${JWT_SECRET:-parity-secret}"

cd "$DIR"
[ -d node_modules ] || npm ci --no-audit --no-fund --loglevel=error
npx prisma generate >/dev/null
npx esbuild src/main.ts --bundle --platform=node --outfile=dist/main.js --packages=external --log-level=warning
exec node -r "$ROOT/scripts/node-compat.cjs" dist/main.js
