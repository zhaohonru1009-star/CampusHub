SELECT current_setting('server_version') version,(SELECT count(*) FROM students) students,(SELECT count(*) FROM teachers) teachers,(SELECT count(*) FROM courses) courses,(SELECT count(*) FROM course_offerings) offerings,(SELECT count(*) FROM enrollments) enrollments;
\echo === 基线：仅移除两条被比较的非唯一索引 ===
BEGIN;
DROP INDEX ix_enrollments_active_offering, ix_enrollments_student_history;
\echo 名单查询
EXPLAIN (ANALYZE,BUFFERS) SELECT student_id FROM enrollments WHERE offering_id=1530 AND dropped_at IS NULL ORDER BY student_id;
\echo 个人选课历史
EXPLAIN (ANALYZE,BUFFERS) SELECT offering_id,enrolled_at,dropped_at FROM enrollments WHERE student_id=5600 ORDER BY enrolled_at DESC LIMIT 20;
\echo 全表统计
EXPLAIN (ANALYZE,BUFFERS) SELECT count(*) FROM enrollments WHERE dropped_at IS NULL;
ROLLBACK;
\echo === 使用实际业务索引 ===
\echo 名单查询
EXPLAIN (ANALYZE,BUFFERS) SELECT student_id FROM enrollments WHERE offering_id=1530 AND dropped_at IS NULL ORDER BY student_id;
\echo 个人选课历史
EXPLAIN (ANALYZE,BUFFERS) SELECT offering_id,enrolled_at,dropped_at FROM enrollments WHERE student_id=5600 ORDER BY enrolled_at DESC LIMIT 20;
\echo 全表统计
EXPLAIN (ANALYZE,BUFFERS) SELECT count(*) FROM enrollments WHERE dropped_at IS NULL;
