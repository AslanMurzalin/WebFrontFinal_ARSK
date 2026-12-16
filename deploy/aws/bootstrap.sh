#!/usr/bin/env bash
# Одноразовая настройка свежего EC2 (Amazon Linux 2023 или Ubuntu 22.04/24.04).
# Запуск:  curl -fsSL <raw-url>/deploy/aws/bootstrap.sh | bash
#   или:   git clone <repo> && cd <repo> && bash deploy/aws/bootstrap.sh [PUBLIC_IP]
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/AslanMurzalin/WebFrontFinal_ARSK.git}"
BRANCH="${BRANCH:-main}"
APP_DIR="${APP_DIR:-$HOME/app}"

# --- Docker ---
if ! command -v docker >/dev/null; then
  if command -v dnf >/dev/null; then
    sudo dnf install -y docker git
    sudo systemctl enable --now docker
    sudo mkdir -p /usr/local/lib/docker/cli-plugins
    sudo curl -fsSL "https://github.com/docker/compose/releases/download/v2.29.7/docker-compose-linux-$(uname -m)" \
      -o /usr/local/lib/docker/cli-plugins/docker-compose
    sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
  else
    curl -fsSL https://get.docker.com | sudo sh
    sudo apt-get install -y git
  fi
  sudo usermod -aG docker "$USER" || true
fi
DOCKER="docker"; docker info >/dev/null 2>&1 || DOCKER="sudo docker"

# --- Swap (на 2 ГБ сборка Next.js иначе может упасть по памяти) ---
if ! swapon --show | grep -q .; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

# --- Код ---
if [ -d .git ] && [ -f deploy/aws/docker-compose.prod.yml ]; then
  APP_DIR="$(pwd)"
elif [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" pull --ff-only
else
  git clone --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
fi
cd "$APP_DIR/deploy/aws"

# --- Публичный адрес (Elastic IP) ---
HOST="${1:-${PUBLIC_HOST:-}}"
if [ -z "$HOST" ]; then
  TOKEN=$(curl -fsS -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')
  HOST=$(curl -fsS -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
fi
echo "PUBLIC_HOST=$HOST"

# --- .env с секретами (создаётся один раз) ---
if [ ! -f .env ]; then
  rnd() { openssl rand -hex 32; }
  PGPASS=$(openssl rand -hex 16)
  cat > .env <<ENV
PUBLIC_HOST=$HOST
APP_ENV=prod
CORS_ORIGINS=http://$HOST
POSTGRES_PASSWORD=$PGPASS
DATABASE_URL=postgresql+asyncpg://webfront:$PGPASS@postgres:5432/webfront
REDIS_URL=redis://redis:6379/0
JWT_SECRET=$(rnd)
VOICE_PROVIDER=mock
LIVEKIT_API_SECRET=$(rnd)
TELEGRAM_PROVIDER=mock
TELEGRAM_WEBHOOK_SECRET=$(rnd)
STORAGE_PROVIDER=s3
S3_BUCKET=webfront-media
S3_ENDPOINT_URL=http://$HOST:9000
S3_ACCESS_KEY=$(openssl rand -hex 10)
S3_SECRET_KEY=$(rnd)
ENV
  chmod 600 .env
else
  echo ".env уже существует — не перезаписываю (если IP изменился, поправь PUBLIC_HOST, CORS_ORIGINS, S3_ENDPOINT_URL)"
fi

$DOCKER compose -f docker-compose.prod.yml --env-file .env up -d --build
$DOCKER compose -f docker-compose.prod.yml ps
echo
echo "Готово: http://$HOST   (проверка API: http://$HOST/api/v1/readyz)"
