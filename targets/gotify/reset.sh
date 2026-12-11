#!/usr/bin/env bash
# Restarts one side with empty data: ./reset.sh old|new
set -euo pipefail
cd "$(dirname "$0")"
side=$1
port=$([ "$side" = old ] && echo "${OLD_PORT:-8601}" || echo "${NEW_PORT:-8602}")
pids=$(lsof -tiTCP:"$port" -sTCP:LISTEN || true)
[ -n "$pids" ] && kill $pids
while lsof -tiTCP:"$port" -sTCP:LISTEN >/dev/null; do sleep 0.05; done
mkdir -p logs
if [ "$side" = old ]; then
  rm -rf data/old && mkdir -p data/old
  (cd data/old && GOTIFY_SERVER_PORT=$port GOTIFY_SERVER_LISTENADDR=127.0.0.1 exec nohup ../../old/gotify >../../logs/old.log 2>&1 </dev/null) &
else
  rm -rf data/new && mkdir -p data/new
  JAC_GOTIFY_JAC_LISTEN=127.0.0.1:$port JAC_GOTIFY_JAC_DATA=data/new nohup new/dist/gotify_jac-* >logs/new.log 2>&1 </dev/null &
fi
for _ in $(seq 600); do
  curl -sf -o /dev/null "127.0.0.1:$port/health" && exit 0
  sleep 0.05
done
echo "$side did not start on $port" >&2; exit 1
