#!/usr/bin/env bash
# Fetches the Express RealWorld app at a pinned commit into targets/realworld/old.
set -euo pipefail
REPO=https://github.com/gothinkster/node-express-realworld-example-app
COMMIT=30b68e1e881462b2f4164ea09ab4c4f5699c7b0b
DIR="$(cd "$(dirname "$0")/.." && pwd)/targets/realworld/old"

if [ ! -d "$DIR/.git" ]; then
  git clone -q "$REPO" "$DIR"
fi
git -C "$DIR" fetch -q origin "$COMMIT"
git -C "$DIR" checkout -q "$COMMIT"
echo "target at $(git -C "$DIR" rev-parse --short HEAD)"
