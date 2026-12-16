CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at=now(); RETURN NEW; END $$;
DO $$ DECLARE t text;
BEGIN
 FOREACH t IN ARRAY ARRAY['users','courses','course_offerings','grades','announcements','system_settings'] LOOP
  EXECUTE format('CREATE TRIGGER touch_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at()',t);
 END LOOP;
END $$;

CREATE FUNCTION log_grade_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND OLD.score=NEW.score AND OLD.published_at IS NOT DISTINCT FROM NEW.published_at THEN RETURN NEW; END IF;
 INSERT INTO grade_logs(enrollment_id,actor_id,old_score,new_score,action)
 VALUES(COALESCE(NEW.enrollment_id,OLD.enrollment_id),nullif(current_setting('campushub.actor_id',true),'')::bigint,OLD.score,NEW.score,TG_OP);
 RETURN COALESCE(NEW,OLD);
END $$;
CREATE TRIGGER audit_grades AFTER INSERT OR UPDATE OR DELETE ON grades FOR EACH ROW EXECUTE FUNCTION log_grade_change();

CREATE FUNCTION enforce_schedule() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE target course_offerings;
BEGIN
 SELECT * INTO STRICT target FROM course_offerings WHERE id=NEW.offering_id;
 PERFORM id FROM semesters WHERE id=target.semester_id FOR UPDATE;
 IF target.capacity > (SELECT capacity FROM classrooms WHERE id=NEW.classroom_id) THEN
  RAISE EXCEPTION '教室容量小于教学班容量' USING ERRCODE='23514';
 END IF;
 IF EXISTS(SELECT 1 FROM schedules s JOIN course_offerings o ON o.id=s.offering_id
  WHERE o.semester_id=target.semester_id AND s.id IS DISTINCT FROM NEW.id AND schedule_intersects(s,NEW)
  AND (s.classroom_id=NEW.classroom_id OR o.teacher_id=target.teacher_id)) THEN
  RAISE EXCEPTION '该时段的教室或教师已有排课' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER check_schedule BEFORE INSERT OR UPDATE ON schedules FOR EACH ROW EXECUTE FUNCTION enforce_schedule();

CREATE FUNCTION check_course_prerequisite_cycle() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(30431,1);
 IF EXISTS (WITH RECURSIVE chain(id) AS (
  SELECT NEW.prerequisite_id UNION SELECT p.prerequisite_id FROM course_prerequisites p JOIN chain c ON c.id=p.course_id
 ) SELECT 1 FROM chain WHERE id=NEW.course_id) THEN
  RAISE EXCEPTION '先修课程不能形成循环' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER check_prerequisite_cycle BEFORE INSERT ON course_prerequisites FOR EACH ROW EXECUTE FUNCTION check_course_prerequisite_cycle();
