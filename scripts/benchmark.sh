#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
name=campushub_tmp_perf_$(date +%s)_$$
trap 'cleanup_db "$name"' EXIT
new_db "$name"
./database/schema/build-ddl.sh | psql_db -q -d "$name"
psql_db -q -d "$name" < database/seeds/performance.sql
psql_db -d "$name" < database/queries/02_explain.sql
