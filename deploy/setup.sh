#!/usr/bin/env bash
# Initial VM setup — run ONCE on a fresh Ubuntu 24.04 Lightsail instance
# after rsync'ing this repo to /opt/stock-analysis (or git cloning).
#
#   sudo bash deploy/setup.sh
#
# Idempotent: re-running won't break anything but will re-trigger builds.

set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TIMEZONE="Asia/Taipei"

echo_step() { printf "\n\033[1;36m>>> %s\033[0m\n" "$1"; }

# 1. System update + timezone
echo_step "Setting timezone to $TIMEZONE and updating apt..."
timedatectl set-timezone "$TIMEZONE"
apt-get update -qq
apt-get upgrade -y -qq

# 2. Install Docker + compose plugin
if ! command -v docker >/dev/null 2>&1; then
    echo_step "Installing Docker..."
    curl -fsSL https://get.docker.com | sh
fi
if ! docker compose version >/dev/null 2>&1; then
    echo "ERROR: docker compose plugin not installed (expected with get.docker.com)" >&2
    exit 1
fi

# 3. Firewall (host-level; Lightsail has its own firewall too)
echo_step "Configuring ufw..."
apt-get install -y -qq ufw
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 443/udp   # HTTP/3
echo "y" | ufw enable

# 4. Generate .env if missing
cd "$APP_DIR"
if [ ! -f .env ]; then
    echo_step "Creating .env from deploy/.env.example..."
    cp deploy/.env.example .env
    PGPASS=$(openssl rand -base64 32 | tr -d '=+/' | head -c 32)
    sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$PGPASS|" .env
    chmod 600 .env
    echo "Wrote .env (POSTGRES_PASSWORD generated)."
else
    echo_step ".env already exists — leaving it alone."
fi

# 5. Build frontend (one-off Node container)
echo_step "Building frontend (Vite)..."
docker compose -f docker-compose.prod.yml --profile build run --rm frontend-build

# 6. Build backend image + start everything
echo_step "Building backend image and starting all services..."
docker compose -f docker-compose.prod.yml up -d --build

# 7. Wait for postgres + run alembic
echo_step "Waiting for postgres..."
for i in {1..30}; do
    if docker compose -f docker-compose.prod.yml exec -T postgres \
        pg_isready -U stock -d stock_analysis >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

echo_step "Running alembic migrations..."
docker compose -f docker-compose.prod.yml exec -T backend alembic upgrade head

# 8. Install cron jobs for EOD (16:00 main, 20:00 backup)
echo_step "Installing EOD cron jobs..."
mkdir -p /var/log/stock-eod
CRON_CMD="cd $APP_DIR && docker compose -f docker-compose.prod.yml exec -T backend python -m scripts.fetch_eod"
( crontab -l 2>/dev/null | grep -v "stock-analysis fetch_eod" || true
  echo "# stock-analysis fetch_eod main"
  echo "0 16 * * * $CRON_CMD >> /var/log/stock-eod/eod.log 2>&1"
  echo "# stock-analysis fetch_eod backup"
  echo "0 20 * * * $CRON_CMD >> /var/log/stock-eod/eod.log 2>&1"
) | crontab -

echo_step "Setup complete."
cat <<EOF

Next steps:
  1. Confirm DNS: dig +short $(grep ^DOMAIN .env | cut -d= -f2)
     should return this VM's public IP.
  2. Watch Caddy obtain the cert:
       docker compose -f docker-compose.prod.yml logs -f caddy
  3. Visit https://$(grep ^DOMAIN .env | cut -d= -f2) — health check at /healthz.
  4. Backfill ~13 months of history (one-off, ~30 min):
       docker compose -f docker-compose.prod.yml exec -T backend \\
         python -m scripts.fetch_eod \\
         --start-date 2025-04-01 --end-date $(date -I)
  5. Verify: docker compose -f docker-compose.prod.yml exec backend python -m scripts.verify

EOF
