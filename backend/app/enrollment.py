import time

from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError

from .db import audit, engine, one, rows, run, scalar


def reject(message, code=409):
    raise HTTPException(code, message)


def lock_offering(db, offering_id):
    # 先锁学期，再锁教学班。相同学期的资格检查和写入是串行的。
    semester = scalar(db, 'SELECT semester_id FROM course_offerings WHERE id=:id', id=offering_id)
    if semester is None:
        reject('教学班不存在', 404)
    run(db, 'SELECT id FROM semesters WHERE id=:id FOR UPDATE', id=semester)
    run(db, 'SELECT id FROM course_offerings WHERE id=:id FOR UPDATE', id=offering_id)
    return one(db, '''SELECT o.*,se.credit_limit,se.is_current AND now() BETWEEN se.enrollment_start AND se.enrollment_end AS open
        FROM v_offerings o JOIN semesters se ON se.id=o.semester_id WHERE o.id=:id''', id=offering_id)


def eligibility(db, target, student_id, override_window=False):
    student = one(db, 'SELECT major_id,eligible,enabled FROM v_student_directory WHERE user_id=:id', id=student_id)
    if not student or not student['eligible'] or not student['enabled']:
        return '该学生没有选课资格'
    if target['archived'] or (not target['open'] and not override_window):
        return '该教学班当前未开放选课'
    if target['eligible_major_id'] and target['eligible_major_id'] != student['major_id']:
        return '该教学班仅对指定专业开放'
    args = {'sid': student_id, 'sem': target['semester_id'], 'cid': target['course_id'], 'oid': target['id']}
    prior = one(db, '''SELECT COALESCE(sum(c.credits),0) credits,COALESCE(bool_or(o.course_id=:cid),false) duplicate
        FROM enrollments e JOIN course_offerings o ON o.id=e.offering_id JOIN courses c ON c.id=o.course_id
        WHERE e.student_id=:sid AND o.semester_id=:sem AND e.dropped_at IS NULL''', **args)
    if prior['duplicate']:
        return '本学期已选此课程'
    if prior['credits'] + target['credits'] > target['credit_limit']:
        return '选课后将超过学期学分上限'
    if scalar(db, 'SELECT EXISTS(SELECT 1 FROM missing_prerequisites(:sid,:cid,:sem))', **args):
        return '尚未修完并通过本课程的先修课程'
    if scalar(db, '''SELECT EXISTS(SELECT 1 FROM enrollments e JOIN schedules old ON old.offering_id=e.offering_id
        JOIN schedules new ON new.offering_id=:oid JOIN course_offerings o ON o.id=e.offering_id
        WHERE e.student_id=:sid AND e.dropped_at IS NULL AND o.semester_id=:sem AND schedule_intersects(old,new))''', **args):
        return '该教学班与已选课程时间冲突'
    return None


def notify(db, student, title, body):
    run(db, 'INSERT INTO notifications(user_id,title,body) VALUES(:id,:title,:body)', id=student, title=title, body=body)


def promote(db, target, actor):
    if not target['open'] or target['archived']:
        return 0
    available = scalar(db, 'SELECT remaining FROM v_offering_capacity WHERE id=:id', id=target['id'])
    if available <= 0:
        return 0
    promoted = 0
    for waiting in rows(db, '''SELECT id,student_id FROM waitlists WHERE offering_id=:id AND status='waiting'
        ORDER BY created_at,id FOR UPDATE''', id=target['id']):
        student = waiting['student_id']
        reason = eligibility(db, target, student)
        status = 'ineligible' if reason else 'promoted'
        run(db, 'UPDATE waitlists SET status=:status,resolved_at=now() WHERE id=:id', status=status, id=waiting['id'])
        if reason:
            notify(db, student, '候补未通过', f"{target['name']}：{reason}")
        else:
            eid = scalar(db, 'INSERT INTO enrollments(student_id,offering_id) VALUES(:sid,:oid) RETURNING id', sid=student, oid=target['id'])
            notify(db, student, '候补递补成功', f"你已选上《{target['name']}》。请在课表中查看安排。")
            audit(db, actor, 'enrollment.promote', 'enrollments', eid, student_id=student)
            promoted += 1
            if promoted >= available:
                break
    return promoted


def change(db, actor, student_id, offering_id, action, admin=False):
    target = lock_offering(db, offering_id)
    args = {'sid': student_id, 'oid': offering_id}
    if action == 'drop':
        if not admin and not target['open']:
            reject('当前不在退课时间内')
        eid = scalar(db, '''UPDATE enrollments e SET dropped_at=now() WHERE student_id=:sid AND offering_id=:oid
            AND dropped_at IS NULL AND NOT EXISTS(SELECT 1 FROM grades g WHERE g.enrollment_id=e.id) RETURNING id''', **args)
        if not eid:
            reject('未找到可退课程，已录入成绩的课程不能退课')
        audit(db, actor, 'enrollment.drop', 'enrollments', eid, student_id=student_id)
        return {'status': 'dropped', 'promoted': promote(db, target, actor)}
    if action == 'cancel':
        wid = scalar(db, '''UPDATE waitlists SET status='cancelled',resolved_at=now()
           WHERE student_id=:sid AND offering_id=:oid AND status='waiting' RETURNING id''', **args)
        if not wid:
            reject('没有待处理的候补记录')
        audit(db, actor, 'waitlist.cancel', 'waitlists', wid, student_id=student_id)
        return {'status': 'cancelled'}
    reason = eligibility(db, target, student_id, admin)
    if reason:
        reject(reason)
    already = scalar(db, "SELECT id FROM waitlists WHERE student_id=:sid AND offering_id=:oid AND status='waiting'", **args)
    if already:
        reject('你已在该教学班候补队列中')
    remaining = scalar(db, 'SELECT remaining FROM v_offering_capacity WHERE id=:oid', **args)
    if remaining > 0 and target['waiting'] > 0 and target['open']:
        remaining -= promote(db, target, actor)
    if remaining > 0:
        eid = scalar(db, 'INSERT INTO enrollments(student_id,offering_id) VALUES(:sid,:oid) RETURNING id', **args)
        audit(db, actor, 'enrollment.add', 'enrollments', eid, student_id=student_id)
        return {'status': 'enrolled', 'id': eid}
    wid = scalar(db, 'INSERT INTO waitlists(student_id,offering_id) VALUES(:sid,:oid) RETURNING id', **args)
    audit(db, actor, 'waitlist.join', 'waitlists', wid, student_id=student_id)
    return {'status': 'waiting', 'id': wid}


def execute_change(actor, student_id, offering_id, action, admin=False, database=engine):
    for attempt in range(3):
        try:
            with database.begin() as db:
                return change(db, actor, student_id, offering_id, action, admin)
        except DBAPIError as exc:
            if getattr(exc.orig, 'sqlstate', None) not in ('40P01', '40001'):
                raise
            if attempt == 2:
                reject('系统繁忙，请稍后重试', 503)
            time.sleep(0.025 * (2 ** attempt))
