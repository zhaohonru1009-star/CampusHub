\set ON_ERROR_STOP on
BEGIN;
INSERT INTO departments(code,name) VALUES('PERF','性能测试学院');
INSERT INTO academic_years(start_year) VALUES(2098);
INSERT INTO semesters(academic_year_id,term,name,start_date,end_date,is_current,credit_limit,enrollment_start,enrollment_end)
 SELECT id,1,'性能学期',current_date,current_date+120,true,60,now()-interval '1 day',now()+interval '30 days' FROM academic_years;
INSERT INTO users(id,username,name,password_hash)
 SELECT n,'perf_student_'||n,'性能学生 '||n,'unusable-perf-data' FROM generate_series(1,10000) n;
INSERT INTO users(id,username,name,password_hash)
 SELECT 10000+n,'perf_teacher_'||n,'性能教师 '||n,'unusable-perf-data' FROM generate_series(1,500) n;
INSERT INTO students(user_id,student_no) SELECT n,(200000000+n)::text FROM generate_series(1,10000) n;
INSERT INTO teachers(user_id,employee_no,department_id) SELECT 10000+n,'t'||(10000+n)::text,1 FROM generate_series(1,500) n;
INSERT INTO courses(id,code,name,department_id,kind,credits)
 SELECT n,'P'||lpad(n::text,4,'0'),'性能课程 '||n,1,CASE WHEN n%3=0 THEN '必修' ELSE '选修' END,2 FROM generate_series(1,1000) n;
INSERT INTO course_offerings(id,course_id,semester_id,teacher_id,section,capacity)
 SELECT n,1+(n-1)%1000,1,10001+(n-1)%500,1+(n-1)/1000,60 FROM generate_series(1,3000) n;
INSERT INTO enrollments(student_id,offering_id,enrolled_at,dropped_at)
 SELECT student,1+((student-1)*7+slot*173)%3000,
        now()-(1+((student+slot)%6))*interval '1 day', CASE WHEN (student+slot)%10=0 THEN now()-interval '10 hours' END
 FROM generate_series(1,10000) student CROSS JOIN generate_series(0,9) slot;
SELECT setval(pg_get_serial_sequence('users','id'),10500);
SELECT setval(pg_get_serial_sequence('courses','id'),1000);
SELECT setval(pg_get_serial_sequence('course_offerings','id'),3000);
COMMIT;
VACUUM (ANALYZE) enrollments;
