#!/usr/bin/env bash
# Redeploy after code changes. Run on the VM after pulling/rsyncing latest.
#
#   bash deploy/redeploy.sh
#
# Rebuilds whatever changed; postgres data + Caddy certs are preserved
# in their named volumes, so this is safe to run anytime.

set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$APP_DIR"

echo ">>> Rebuilding frontend..."
docker compose -f docker-compose.prod.yml --profile build run --rm frontend-build

echo ">>> Rebuilding backend image + restarting..."
docker compose -f docker-compose.prod.yml up -d --build

echo ">>> Running alembic migrations (no-op if up to date)..."
docker compose -f docker-compose.prod.yml exec -T backend alembic upgrade head

echo ">>> Done."
docker compose -f docker-compose.prod.yml ps
