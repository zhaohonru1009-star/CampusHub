#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
if [[ $# != 2 || ! -f "$1" ]]; then printf '用法：%s <备份文件> <全新的恢复库名称>\n' "$0" >&2; exit 2; fi
valid_db "$2"
new_db "$2"
docker compose exec -T db sh -c 'exec pg_restore --single-transaction --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d "$1"' db "$2" < "$1"
printf '恢复到数据库 %s。\n' "$2"
