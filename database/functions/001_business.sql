CREATE FUNCTION schedule_intersects(a schedules,b schedules) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
 SELECT a.weekday=b.weekday AND a.start_period<=b.end_period AND b.start_period<=a.end_period
 AND a.start_week<=b.end_week AND b.start_week<=a.end_week
$$;

CREATE FUNCTION missing_prerequisites(p_student bigint,p_course bigint,p_semester bigint) RETURNS SETOF bigint
LANGUAGE sql STABLE AS $$
 SELECT p.prerequisite_id FROM course_prerequisites p WHERE p.course_id=p_course AND NOT EXISTS (
  SELECT 1 FROM v_published_grades g JOIN semesters s ON s.id=g.semester_id
  WHERE g.student_id=p_student AND g.course_id=p.prerequisite_id AND g.score>=60
    AND s.end_date < (SELECT start_date FROM semesters WHERE id=p_semester)
 )
$$;

CREATE FUNCTION score_to_gpa(p_score numeric) RETURNS numeric LANGUAGE sql STABLE STRICT AS $$
 SELECT (rule->>1)::numeric FROM system_settings s CROSS JOIN LATERAL jsonb_array_elements(s.value) rule
 WHERE s.key='gpa_scale' AND p_score >= (rule->>0)::numeric ORDER BY (rule->>0)::numeric DESC LIMIT 1
$$;
