CREATE VIEW v_student_directory AS
SELECT s.*, u.username, u.name, u.email, u.phone, u.enabled, c.name AS class_name, c.major_id,
 m.name AS major_name, m.department_id, d.name AS department_name
FROM students s JOIN users u ON u.id=s.user_id LEFT JOIN classes c ON c.id=s.class_id
LEFT JOIN majors m ON m.id=c.major_id LEFT JOIN departments d ON d.id=m.department_id;

CREATE VIEW v_offering_capacity AS
SELECT o.id, o.capacity, COALESCE(e.enrolled,0)::int AS enrolled,
 (o.capacity-COALESCE(e.enrolled,0))::int AS remaining, COALESCE(w.waiting,0)::int AS waiting
FROM course_offerings o
LEFT JOIN (SELECT offering_id,count(*) enrolled FROM enrollments WHERE dropped_at IS NULL GROUP BY offering_id) e ON e.offering_id=o.id
LEFT JOIN (SELECT offering_id,count(*) waiting FROM waitlists WHERE status='waiting' GROUP BY offering_id) w ON w.offering_id=o.id;

CREATE VIEW v_offerings AS
SELECT o.*, c.code, c.name, c.kind, c.credits, c.archived, c.description, c.department_id, d.name AS department_name,
 u.name AS teacher_name, se.name AS semester_name, se.is_current, se.start_date, se.enrollment_start, se.enrollment_end,
 v.enrolled, v.remaining, v.waiting
FROM course_offerings o JOIN courses c ON c.id=o.course_id JOIN departments d ON d.id=c.department_id
JOIN users u ON u.id=o.teacher_id JOIN semesters se ON se.id=o.semester_id JOIN v_offering_capacity v ON v.id=o.id;

CREATE VIEW v_published_grades AS
SELECT e.student_id, e.offering_id, e.id AS enrollment_id, o.semester_id, c.id AS course_id, c.code, c.name,
 c.credits, g.score, g.published_at
FROM grades g JOIN enrollments e ON e.id=g.enrollment_id JOIN course_offerings o ON o.id=e.offering_id
JOIN courses c ON c.id=o.course_id WHERE g.published_at IS NOT NULL AND e.dropped_at IS NULL;
