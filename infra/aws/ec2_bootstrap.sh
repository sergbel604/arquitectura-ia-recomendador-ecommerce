#!/usr/bin/env bash
# Script de bootstrap para instancia AWS EC2 (Ubuntu 22.04 / 24.04) con Docker + TLS autofirmado o Let's Encrypt
set -euo pipefail

sudo apt-get update -y
sudo apt-get install -y docker.io docker-compose-v2 openssl git

sudo systemctl enable --now docker
sudo usermod -aG docker ubuntu || true

mkdir -p infra/nginx/certs
if [ ! -f infra/nginx/certs/fullchain.pem ]; then
  PUBLIC_IP=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 || echo "localhost")
  openssl req -x509 -nodes -days 90 -newkey rsa:2048 \
    -keyout infra/nginx/certs/privkey.pem \
    -out infra/nginx/certs/fullchain.pem \
    -subj "/CN=${PUBLIC_IP}/O=DuocUC-EP3"
fi

echo "Listo. Configura .env y ejecuta: cd infra && sudo docker compose up --build -d"
