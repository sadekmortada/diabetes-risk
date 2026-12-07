#!/bin/bash
# One-time setup on a fresh Ubuntu EC2 instance: Docker + 2 GB swap.
set -euo pipefail
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
  usermod -aG docker ubuntu
fi
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
docker --version
docker compose version
echo "Setup done. Next: cp .env.example .env && nano .env"
