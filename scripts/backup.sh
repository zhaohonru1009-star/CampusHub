#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
umask 077
if [[ "${1:-}" == --list ]]; then
  if [[ -d backups ]]; then find backups -maxdepth 1 -type f -name '*.dump' -printf '%TY-%Tm-%Td %TH:%TM:%TS  %s bytes  %f\n' | sort -r; fi
  exit 0
fi
name=${1:-}
if [[ -n "$name" ]]; then valid_db "$name"; fi
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
label=${name:-campushub}
partial=$(mktemp "$PWD/backups/${label}-${stamp}-XXXXXX.partial")
trap 'if [[ -f "$partial" ]]; then unlink "$partial"; fi' EXIT
file=${partial%.partial}.dump
docker compose exec -T db sh -c 'exec pg_dump --format=custom --no-owner --no-acl -U "$POSTGRES_USER" "${1:-$POSTGRES_DB}"' db "$name" > "$partial"
test -s "$partial"
mv "$partial" "$file"
size=$(wc -c < "$file")
psql_db -d "${name:-$(docker compose exec -T db printenv POSTGRES_DB)}" -q -v filename="${file##*/}" -v bytes="$size" <<'SQL'
INSERT INTO backup_records(filename,size_bytes) VALUES (:'filename',:'bytes');
SQL
printf '%s\n' "$file"
