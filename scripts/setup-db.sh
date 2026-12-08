#!/usr/bin/env bash
# Creates the parity store DB and two identical target DBs (old + new) from the target's migrations.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PG_URL="${PG_URL:-postgresql://postgres@localhost:5432}"
MIGRATIONS="$ROOT/targets/realworld/old/src/prisma/migrations"

psql "$PG_URL/postgres" -qc "select 1 from pg_database where datname='parity'" -At | grep -q 1 \
  || psql "$PG_URL/postgres" -qc "create database parity"

for db in "${OLD_DB:-realworld_old}" "${NEW_DB:-realworld_new}"; do
  psql "$PG_URL/postgres" -qc "drop database if exists $db with (force)"
  psql "$PG_URL/postgres" -qc "create database $db"
  for f in $(ls "$MIGRATIONS"/*/migration.sql | sort); do
    psql "$PG_URL/$db" -q -v ON_ERROR_STOP=1 -f "$f"
  done
  echo "ready: $db"
done
