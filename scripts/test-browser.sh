#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(node -p "require('./frontend/node_modules/@playwright/test/package.json').version")
docker run --rm --network host --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD:$PWD" -w "$PWD/frontend" "mcr.microsoft.com/playwright:v${version}-noble" npm run e2e
