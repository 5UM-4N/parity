#!/bin/bash
# Installs Docker and starts the compose stack on first boot.
set -euxo pipefail
apt-get update
apt-get install -y docker.io docker-compose-v2 git
git clone --branch "${ref}" "${repo}" /opt/parity
cd /opt/parity
./scripts/fetch-target.sh
docker compose up -d --build
