#!/usr/bin/env bash
# Builds Gotify (Go) and fetches gotify-jac (the Jac port) at pinned commits.
set -euo pipefail
cd "$(dirname "$0")"
GOTIFY=f9b1bc6572545ab1aaec99c5d928d7708711233b
PORT=8071ed7c8a88f6a77e5bc94580546e760fed071a

[ -d old/.git ] || git clone -q https://github.com/gotify/server old
git -C old fetch -q origin "$GOTIFY" && git -C old checkout -q "$GOTIFY"
# the web UI is not under test: stub the files it embeds
mkdir -p old/ui/build/static && touch old/ui/build/index.html old/ui/build/static/stub
[ -f old/ui/build/manifest.json ] || echo '{}' > old/ui/build/manifest.json
(cd old && go build -o gotify .)

[ -d new/.git ] || git clone -q https://github.com/ThiruvarankanM/gotify-jac new
git -C new fetch -q origin "$PORT" && git -C new checkout -q "$PORT"
# build the port once with neojac; reset.sh runs the native binary, so later neojac updates can't change it
if [ ! -x new/dist/gotify_jac-$(uname -s | sed s/Darwin/macos/ | tr A-Z a-z)-$(uname -m | sed s/arm64/aarch64/) ]; then
  (cd new && neojac build)
fi
echo "gotify $(git -C old rev-parse --short HEAD), gotify-jac $(git -C new rev-parse --short HEAD)"
