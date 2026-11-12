#!/usr/bin/env bash
# One-time setup on a fresh Ubuntu 24.04 EC2 instance. Run as a sudo user from the repo root:
#   sudo bash deploy/setup-ec2.sh brief.yourdomain.com
# Re-running is safe. It never prints the database password.
set -euo pipefail
DOMAIN="${1:?usage: setup-ec2.sh <domain>}"
APP=/opt/rivalbrief

apt-get update -y
apt-get install -y postgresql debian-keyring debian-archive-keyring apt-transport-https curl rsync
if ! command -v caddy >/dev/null; then
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y && apt-get install -y caddy
fi
if ! command -v node >/dev/null; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && apt-get install -y nodejs
fi
id rivalbrief >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin rivalbrief
sudo -u rivalbrief bash -c 'command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh'

# Database and role (password generated once, stored only in /etc/rivalbrief.env)
if [ ! -f /etc/rivalbrief.env ]; then
  PW=$(openssl rand -hex 24)
  sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE ROLE rivalbrief LOGIN PASSWORD '$PW'" || true
  sudo -u postgres psql -c "CREATE DATABASE rivalbrief OWNER rivalbrief" || true
  umask 077
  cat > /etc/rivalbrief.env <<EOF
RB_DATABASE_URL=postgresql://rivalbrief:$PW@127.0.0.1:5432/rivalbrief
RB_COOKIE_SECURE=true
RB_SIGNUP_DOMAINS=
# Instagram collector (optional): a logged-in session for the mobile API
RB_IG_SESSIONID=
RB_IG_DS_USER_ID=
EOF
  chown root:rivalbrief /etc/rivalbrief.env && chmod 640 /etc/rivalbrief.env
fi

# Code
mkdir -p $APP
rsync -a --delete --exclude .venv --exclude node_modules --exclude .pgdata --exclude .env ./ $APP/
chown -R rivalbrief:rivalbrief $APP
sudo -u rivalbrief bash -c "cd $APP/backend && ~/.local/bin/uv sync --frozen --no-dev"
# Headless Chromium for the Meta Ad Library session (system libraries need root, the browser does not)
$APP/backend/.venv/bin/playwright install-deps chromium
sudo -u rivalbrief bash -c "cd $APP/backend && .venv/bin/playwright install chromium"
sudo -u rivalbrief bash -c "cd $APP/frontend && npm ci --silent && npm run build"

# Services
sed "s/brief.example.com/$DOMAIN/" deploy/Caddyfile > /etc/caddy/Caddyfile
cp deploy/rivalbrief-api.service deploy/rivalbrief-worker@.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now rivalbrief-api rivalbrief-worker@1 rivalbrief-worker@2
systemctl restart rivalbrief-api rivalbrief-worker@1 rivalbrief-worker@2
systemctl reload caddy
echo "Done. Check: curl -s https://$DOMAIN/api/health"
