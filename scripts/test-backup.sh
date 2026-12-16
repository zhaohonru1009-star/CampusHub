#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
source_db=campushub_tmp_backup_$(date +%s)_$$
target_db=campushub_tmp_restore_$(date +%s)_$$
trap 'cleanup_db "$source_db"; cleanup_db "$target_db"' EXIT
new_db "$source_db"
psql_db -d "$source_db" <<'SQL'
CREATE TABLE backup_records(filename text UNIQUE,size_bytes bigint);
CREATE TABLE sample(id int PRIMARY KEY,note text NOT NULL);
INSERT INTO sample VALUES (1,'CampusHub 恢复校验'),(2,'数据库课程设计');
SQL
before=$(psql_db -d "$source_db" -Atc "SELECT count(*) || ':' || md5(string_agg(note,',' ORDER BY id)) FROM sample")
backup=$(./scripts/backup.sh "$source_db")
bytes=$(wc -c < "$backup")
psql_db -d "$source_db" -c 'DELETE FROM sample'
after_delete=$(psql_db -d "$source_db" -Atc 'SELECT count(*) FROM sample')
[[ "$after_delete" == 0 ]]
./scripts/restore.sh "$backup" "$target_db"
after=$(psql_db -d "$target_db" -Atc "SELECT count(*) || ':' || md5(string_agg(note,',' ORDER BY id)) FROM sample")
[[ "$before" == "$after" ]]
printf '备份大小 %s 字节，备份前 %s，删除后 %s 行，恢复后 %s\n' "$bytes" "$before" "$after_delete" "$after"
