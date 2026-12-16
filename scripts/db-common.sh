#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

psql_db() {
  docker compose exec -T db sh -c 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$@"' db "$@"
}
valid_db() {
  [[ "$1" =~ ^[a-z_][a-z0-9_]{0,62}$ ]] || { printf '数据库名只接受小写字母、数字和下划线。\n' >&2; return 2; }
}
new_db() {
  valid_db "$1"
  docker compose exec -T db sh -c 'exec createdb -U "$POSTGRES_USER" "$1"' db "$1"
}
cleanup_db() {
  [[ "$1" == campushub_tmp_* ]] || return 2
  docker compose exec -T db sh -c 'exec dropdb --if-exists -U "$POSTGRES_USER" "$1"' db "$1"
}
