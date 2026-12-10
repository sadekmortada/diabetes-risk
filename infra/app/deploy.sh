#!/bin/bash
# Deploy a given image, or restart the current one so it reloads the champion model.
#   ./deploy.sh ghcr.io/<owner>/diabetes-risk:sha-<commit>
#   ./deploy.sh --reload
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--reload" ]; then
  docker compose restart app
else
  image="${1:?usage: deploy.sh <image> | --reload}"
  if grep -q '^APP_IMAGE=' .env; then
    sed -i "s|^APP_IMAGE=.*|APP_IMAGE=${image}|" .env
  else
    echo "APP_IMAGE=${image}" >> .env
  fi
  docker compose pull app
  docker compose up -d app
  docker image prune -f > /dev/null
fi
docker compose ps app
