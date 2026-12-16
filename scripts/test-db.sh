#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
name=campushub_tmp_${1:-api}_$(date +%s)_$$
trap 'cleanup_db "$name"' EXIT
case "${1:-api}" in api|concurrency) ;; *) exit 2;; esac
new_db "$name"
docker compose run --rm --no-deps -e POSTGRES_DB="$name" migrate alembic upgrade head
if [[ "${1:-api}" == concurrency ]]; then
  docker compose run --rm --no-deps -e POSTGRES_DB="$name" migrate env PYTHONPATH=/app/backend python /app/tests/concurrency.py
else
  docker compose run --rm --no-deps -e POSTGRES_DB="$name" -e SEED_DEMO=1 migrate sh -ec 'python -m app.seed && PYTHONPATH=/app/backend pytest -q -p no:cacheprovider /app/tests/test_api.py'
fi
