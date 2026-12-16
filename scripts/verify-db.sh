#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .runtime
./scripts/test-db.sh api 2>&1 | tee .runtime/api-tests.log
./scripts/test-db.sh concurrency 2>&1 | tee .runtime/concurrency.log
./scripts/test-backup.sh 2>&1 | tee .runtime/backup-test.log
./scripts/benchmark.sh 2>&1 | tee .runtime/benchmark.log
