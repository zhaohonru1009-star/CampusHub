#!/usr/bin/env bash
source "$(dirname "$0")/db-common.sh"
mkdir -p .runtime
psql_db -q -P pager=off -d "$(docker compose exec -T db printenv POSTGRES_DB)" < database/queries/01_business_queries.sql > .runtime/sql-cases.log
psql_db -At -F $'\t' -d "$(docker compose exec -T db printenv POSTGRES_DB)" > .runtime/data-dictionary.tsv <<'SQL'
SELECT c.table_name,c.column_name,format_type(a.atttypid,a.atttypmod),c.is_nullable,
       COALESCE(c.column_default,CASE c.is_identity WHEN 'YES' THEN 'IDENTITY' END,'')
FROM information_schema.columns c
JOIN pg_class t ON t.relname=c.table_name
JOIN pg_namespace n ON n.oid=t.relnamespace AND n.nspname=c.table_schema
JOIN pg_attribute a ON a.attrelid=t.oid AND a.attname=c.column_name
WHERE c.table_schema='public' AND t.relkind='r' ORDER BY c.table_name,c.ordinal_position;
SQL
psql_db -At -F $'\t' -d "$(docker compose exec -T db printenv POSTGRES_DB)" > .runtime/data-constraints.tsv <<'SQL'
SELECT t.relname,pg_get_constraintdef(c.oid)
FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid JOIN pg_namespace n ON n.oid=t.relnamespace
WHERE n.nspname='public' ORDER BY t.relname,c.contype,c.conname;
SQL
psql_db -P pager=off -d "$(docker compose exec -T db printenv POSTGRES_DB)" <<'SQL'
SELECT count(*) tables FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';
SELECT (SELECT count(*) FROM departments) departments,(SELECT count(*) FROM majors) majors,(SELECT count(*) FROM classes) classes,
       (SELECT count(*) FROM students) students,(SELECT count(*) FROM teachers) teachers,(SELECT count(*) FROM courses) courses,
       (SELECT count(*) FROM course_offerings) offerings,(SELECT count(*) FROM semesters) semesters,(SELECT count(*) FROM classrooms) rooms,
       (SELECT count(*) FROM enrollments) enrollments,(SELECT count(*) FROM grades) grades,(SELECT count(*) FROM waitlists) waitlists;
SELECT count(*) AS over_capacity FROM v_offering_capacity WHERE remaining<0;
SELECT count(*) AS student_conflicts FROM enrollments e JOIN enrollments f ON f.id>e.id AND f.student_id=e.student_id AND e.dropped_at IS NULL AND f.dropped_at IS NULL
JOIN course_offerings o ON o.id=e.offering_id JOIN course_offerings u ON u.id=f.offering_id AND o.semester_id=u.semester_id
JOIN schedules a ON a.offering_id=o.id JOIN schedules b ON b.offering_id=u.id AND schedule_intersects(a,b);
SQL
