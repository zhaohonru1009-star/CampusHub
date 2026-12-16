\set ON_ERROR_STOP on
\pset pager off
-- 01 当前开放学期
SELECT name,enrollment_start,enrollment_end,credit_limit FROM semesters WHERE is_current;
-- 02 按课程学分、编号列出课程目录
SELECT code,name,credits FROM courses WHERE NOT archived ORDER BY credits DESC,code LIMIT 10;
-- 03 课程与受理学院（内连接）
SELECT c.code,c.name,d.name department FROM courses c INNER JOIN departments d ON d.id=c.department_id ORDER BY c.code LIMIT 10;
-- 04 学院学生规模（外连接保留零记录）
SELECT d.name,count(s.user_id) students FROM departments d LEFT JOIN v_student_directory s ON s.department_id=d.id GROUP BY d.id ORDER BY students DESC;
-- 05 本学期选课人数最多的课程
SELECT course_id,name,sum(enrolled) total FROM v_offerings WHERE is_current GROUP BY course_id,name ORDER BY total DESC,name LIMIT 10;
-- 06 当前尚未选课的学生（相关子查询）
SELECT s.student_no,s.name FROM v_student_directory s WHERE NOT EXISTS(SELECT 1 FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id WHERE e.student_id=s.user_id AND e.dropped_at IS NULL AND o.is_current) LIMIT 10;
-- 07 各课程历史公开平均成绩
SELECT code,name,count(*) grades,round(avg(score),2) average FROM v_published_grades GROUP BY code,name ORDER BY average DESC LIMIT 10;
-- 08 教师工作量（教学班、节次×教学周）
SELECT u.name,count(DISTINCT o.id) offerings,coalesce(sum((s.end_period-s.start_period+1)*(s.end_week-s.start_week+1)),0) period_weeks FROM teachers t JOIN users u ON u.id=t.user_id LEFT JOIN course_offerings o ON o.teacher_id=t.user_id LEFT JOIN schedules s ON s.offering_id=o.id GROUP BY u.id ORDER BY period_weeks DESC LIMIT 10;
-- 09 本学期在当前学生中热门的教室
SELECT b.name,c.room,count(*) schedules FROM schedules s JOIN classrooms c ON c.id=s.classroom_id JOIN buildings b ON b.id=c.building_id JOIN semesters se ON se.id=(SELECT semester_id FROM course_offerings WHERE id=s.offering_id) WHERE se.is_current GROUP BY b.name,c.room ORDER BY schedules DESC LIMIT 10;
-- 10 每个专业加权平均分前三名（含同分）
WITH grades AS (SELECT s.major_id,s.student_no,s.name,sum(g.score*g.credits)/sum(g.credits) average FROM v_student_directory s JOIN v_published_grades g ON g.student_id=s.user_id GROUP BY s.major_id,s.student_no,s.name), ranked AS (SELECT *,dense_rank() OVER(PARTITION BY major_id ORDER BY average DESC) place FROM grades) SELECT major_id,student_no,name,round(average,2) average,place FROM ranked WHERE place<=3 ORDER BY major_id,place;
-- 11 所有已发布成绩均及格且至少一门公开成绩
SELECT s.student_no,s.name,count(*) grades FROM v_student_directory s JOIN v_published_grades g ON g.student_id=s.user_id GROUP BY s.user_id,s.student_no,s.name HAVING min(g.score)>=60 ORDER BY s.student_no LIMIT 10;
-- 12 同时获得高等数学与数据库系统原理选课资格（活跃选课交集）
SELECT s.student_no,s.name FROM v_student_directory s WHERE s.user_id IN (
 SELECT e.student_id FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id WHERE e.dropped_at IS NULL AND o.name='高等数学'
 INTERSECT SELECT e.student_id FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id WHERE e.dropped_at IS NULL AND o.name='数据库系统原理') LIMIT 10;
-- 13 当前学期教学班容量利用率
SELECT code,section,enrolled,capacity,round(100.0*enrolled/capacity,1) utilization FROM v_offerings WHERE is_current ORDER BY utilization DESC,id LIMIT 10;
-- 14 学生累计通过学分（同一课程只记一次）
WITH earned AS (SELECT DISTINCT student_id,course_id,credits FROM v_published_grades WHERE score>=60) SELECT e.student_id,s.student_no,sum(e.credits) credits FROM earned e JOIN students s ON s.user_id=e.student_id GROUP BY e.student_id,s.student_no ORDER BY credits DESC LIMIT 10;
-- 15 教师或教室排课冲突核验（预期无记录）
SELECT a.id,b.id,o.semester_id FROM schedules a JOIN schedules b ON b.id>a.id AND schedule_intersects(a,b) JOIN course_offerings o ON o.id=a.offering_id JOIN course_offerings p ON p.id=b.offering_id AND p.semester_id=o.semester_id WHERE a.classroom_id=b.classroom_id OR o.teacher_id=p.teacher_id LIMIT 10;
-- 16 未完成某门课程先修条件的学生
SELECT s.student_no,c.name,need.prerequisite_id FROM students s CROSS JOIN courses c CROSS JOIN semesters se CROSS JOIN LATERAL missing_prerequisites(s.user_id,c.id,se.id) AS need(prerequisite_id) WHERE se.is_current LIMIT 10;
-- 17 学期课程成绩变化（窗口 LAG）
WITH results AS (SELECT g.course_id,g.name,se.start_date,se.name semester,round(avg(g.score),2) average FROM v_published_grades g JOIN semesters se ON se.id=g.semester_id GROUP BY g.course_id,g.name,se.id) SELECT *,average-lag(average) OVER(PARTITION BY course_id ORDER BY start_date) change FROM results ORDER BY course_id,start_date LIMIT 20;
-- 18 按成绩段条件统计
SELECT name,count(*) FILTER(WHERE score<60) failing,count(*) FILTER(WHERE score BETWEEN 60 AND 89.99) passing,count(*) FILTER(WHERE score>=90) excellent FROM v_published_grades GROUP BY course_id,name ORDER BY name LIMIT 10;
-- 19 候补队列顺序（窗口函数）
SELECT o.name,s.student_no,row_number() OVER(PARTITION BY w.offering_id ORDER BY w.created_at,w.id) position FROM waitlists w JOIN v_offerings o ON o.id=w.offering_id JOIN students s ON s.user_id=w.student_id WHERE w.status='waiting';
-- 20 当前学期满员课程
SELECT code,name,section,waiting FROM v_offerings WHERE is_current AND remaining=0 ORDER BY waiting DESC;
-- 21 当前候补人数按课程统计（含多班）
SELECT name,sum(waiting) queue FROM v_offerings WHERE is_current GROUP BY course_id,name HAVING sum(waiting)>0 ORDER BY queue DESC;
-- 22 当前选过课但没收藏任何教学班（EXCEPT）
SELECT student_id FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id WHERE o.is_current AND e.dropped_at IS NULL
EXCEPT SELECT student_id FROM favorites ORDER BY student_id LIMIT 10;
-- 23 待发送/已发送的站内通知中未读统计
SELECT user_id,count(*) unread FROM notifications WHERE read_at IS NULL GROUP BY user_id ORDER BY unread DESC,user_id LIMIT 10;
-- 24 近两周失败登录按天聚合
SELECT created_at::date AS day,count(*) failures FROM login_logs WHERE NOT success AND created_at>=current_date-14 GROUP BY day ORDER BY day;
-- 25 班级选课明细（窗口学分合计）
SELECT s.student_no,o.name,o.credits,sum(o.credits) OVER(PARTITION BY s.user_id,o.semester_id) total FROM enrollments e JOIN v_student_directory s ON s.user_id=e.student_id JOIN v_offerings o ON o.id=e.offering_id WHERE e.dropped_at IS NULL AND o.is_current ORDER BY s.student_no LIMIT 12;
-- 26 显示课程先修链（递归 CTE）
WITH RECURSIVE paths(course_id,prerequisite_id,depth) AS (SELECT course_id,prerequisite_id,1 FROM course_prerequisites UNION ALL SELECT p.course_id,q.prerequisite_id,p.depth+1 FROM paths p JOIN course_prerequisites q ON q.course_id=p.prerequisite_id) SELECT c.name course,k.name prerequisite,p.depth FROM paths p JOIN courses c ON c.id=p.course_id JOIN courses k ON k.id=p.prerequisite_id ORDER BY p.course_id,p.depth;
-- 27 学期内学分超过上限的学生（验收预期为空）
SELECT e.student_id,se.id,sum(c.credits) credits FROM enrollments e JOIN course_offerings o ON o.id=e.offering_id JOIN semesters se ON se.id=o.semester_id JOIN courses c ON c.id=o.course_id WHERE e.dropped_at IS NULL GROUP BY e.student_id,se.id HAVING sum(c.credits)>se.credit_limit LIMIT 10;
-- 28 教室容量审计
SELECT o.id,o.capacity,c.capacity room_capacity FROM schedules s JOIN classrooms c ON c.id=s.classroom_id JOIN course_offerings o ON o.id=s.offering_id WHERE o.capacity>c.capacity;
-- 29 按教师汇总成绩发布、草稿
SELECT u.name,count(*) FILTER(WHERE g.published_at IS NOT NULL) published,count(*) FILTER(WHERE g.published_at IS NULL) drafts FROM grades g JOIN enrollments e ON e.id=g.enrollment_id JOIN course_offerings o ON o.id=e.offering_id JOIN users u ON u.id=o.teacher_id GROUP BY u.id ORDER BY published DESC LIMIT 10;
-- 30 学生累计加权 GPA（已发布成绩）
SELECT student_id,round(sum(score_to_gpa(score)*credits)/sum(credits),2) gpa FROM v_published_grades GROUP BY student_id ORDER BY gpa DESC LIMIT 10;
-- 31 正式选课与候补联合历史
SELECT student_id,offering_id,enrolled_at time,'选课' action FROM enrollments UNION ALL SELECT student_id,offering_id,created_at,'候补' FROM waitlists ORDER BY time DESC LIMIT 10;
-- 32 审查超容量或负剩余
SELECT * FROM v_offering_capacity WHERE remaining<0;
-- 33 近 30 天操作日志分组
SELECT action,count(*) FROM operation_logs WHERE created_at>now()-interval '30 days' GROUP BY action ORDER BY count(*) DESC;
-- 34、35 更新和删除演练，以事务回滚保护原数据
BEGIN;
UPDATE notifications SET read_at=now() WHERE id=(SELECT min(id) FROM notifications WHERE read_at IS NULL) RETURNING id,read_at;
DELETE FROM favorites WHERE (student_id,offering_id)=(SELECT student_id,offering_id FROM favorites ORDER BY student_id,offering_id LIMIT 1) RETURNING student_id,offering_id;
ROLLBACK;
