#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/setup-env.sh "${1:-demo}"
docker compose up -d --build --wait
