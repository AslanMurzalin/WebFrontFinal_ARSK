#!/usr/bin/env bash
# Обновить прод до последнего коммита ветки: bash deploy/aws/update.sh
set -euo pipefail
cd "$(dirname "$0")"
git -C ../.. pull --ff-only
DOCKER="docker"; docker info >/dev/null 2>&1 || DOCKER="sudo docker"
$DOCKER compose -f docker-compose.prod.yml --env-file .env up -d --build
$DOCKER image prune -f
