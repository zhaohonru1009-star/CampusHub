from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query

from .auth import Student
from .catalog import SCHEDULE_FIELDS, SCHEDULE_JOINS, announcements
from .db import DB, one, rows, scalar
from .files import csv_file

router = APIRouter(prefix='/student', tags=['学生'])


def timetable_rows(db, uid, semester=None, week=None):
    return rows(db, f'''SELECT {SCHEDULE_FIELDS},o.name,o.code,o.teacher_name,o.credits,o.semester_name
        FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id JOIN schedules s ON s.offering_id=o.id {SCHEDULE_JOINS}
        WHERE e.student_id=:uid AND e.dropped_at IS NULL
        AND (CASE WHEN CAST(:semester AS bigint) IS NULL THEN o.is_current ELSE o.semester_id=:semester END)
        AND (CAST(:week AS int) IS NULL OR :week BETWEEN s.start_week AND s.end_week)
        ORDER BY s.weekday,s.start_period,o.name''', uid=uid, semester=semester, week=week)


def grade_rows(db, uid, semester=None):
    return rows(db, '''SELECT g.*,se.name semester_name,se.start_date,score_to_gpa(g.score) gpa
        FROM v_published_grades g JOIN semesters se ON se.id=g.semester_id
        WHERE g.student_id=:uid AND (CAST(:semester AS bigint) IS NULL OR g.semester_id=:semester)
        ORDER BY se.start_date DESC,g.code''', uid=uid, semester=semester)


@router.get('/dashboard')
def dashboard(db: DB, user: Student):
    uid = user['id']
    sem = one(db, '''SELECT *,now() BETWEEN enrollment_start AND enrollment_end AS open FROM semesters WHERE is_current''')
    stats = one(db, '''SELECT count(*) courses,COALESCE(sum(o.credits),0) credits FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id
        WHERE e.student_id=:uid AND e.dropped_at IS NULL AND o.is_current''', uid=uid)
    stats['waiting'] = scalar(db, '''SELECT count(*) FROM waitlists w JOIN v_offerings o ON o.id=w.offering_id
        WHERE w.student_id=:uid AND w.status='waiting' AND o.is_current''', uid=uid)
    stats['completed'] = scalar(db, '''SELECT COALESCE(sum(credits),0) FROM
        (SELECT DISTINCT course_id,credits FROM v_published_grades WHERE student_id=:uid AND score>=60) earned''', uid=uid)
    stats['credit_goal'] = scalar(db, "SELECT value FROM system_settings WHERE key='graduation_credits'")
    stats['unread'] = scalar(db, 'SELECT count(*) FROM notifications WHERE user_id=:id AND read_at IS NULL', id=uid)
    now = datetime.now(ZoneInfo('Asia/Shanghai'))
    week = max(1, (now.date() - sem['start_date']).days // 7 + 1) if sem else 1
    table = []
    upcoming = []
    if sem and now.date() <= sem['end_date']:
        every_schedule = timetable_rows(db, uid)
        table = [item for item in every_schedule if item['weekday'] == now.isoweekday() and item['start_week'] <= week <= item['end_week']]
        for item in every_schedule:
            next_week = max(week, item['start_week'])
            if next_week == week and (item['weekday'], item['starts_at']) < (now.isoweekday(), now.time()):
                next_week += 1
            if next_week <= item['end_week']:
                upcoming.append((next_week, item['weekday'], item['starts_at'], item))
        upcoming.sort(key=lambda entry: entry[:3])
    return {'semester': sem, 'stats': stats, 'week': week, 'today': table,
            'next': {**upcoming[0][3], 'week': upcoming[0][0]} if upcoming else None,
            'announcements': announcements(db, user)[:5], 'grades': grade_rows(db, uid)[:4]}


@router.get('/enrollments')
def enrollments(db: DB, user: Student, page: int = Query(1, ge=1)):
    common = '''FROM (SELECT e.offering_id,e.enrolled_at time,e.dropped_at,
          CASE WHEN e.dropped_at IS NULL THEN 'enrolled' ELSE 'dropped' END status,e.id
          FROM enrollments e WHERE e.student_id=:id UNION ALL
          SELECT w.offering_id,w.created_at,w.resolved_at,w.status,w.id FROM waitlists w WHERE w.student_id=:id) r
          JOIN v_offerings o ON o.id=r.offering_id'''
    return {'items': rows(db, '''SELECT r.*,o.name,o.code,o.credits,o.semester_name,o.is_current,o.teacher_name,
            now() BETWEEN o.enrollment_start AND o.enrollment_end AS open,
            CASE WHEN r.status='waiting' THEN (SELECT count(*) FROM waitlists w WHERE w.offering_id=r.offering_id AND w.status='waiting'
            AND (w.created_at,w.id)<=(r.time,r.id)) END AS position ''' + common + ' ORDER BY r.time DESC,r.id DESC LIMIT 20 OFFSET :offset',
            id=user['id'], offset=(page - 1) * 20), 'total': scalar(db, 'SELECT count(*) ' + common, id=user['id'])}


@router.get('/timetable')
def timetable(db: DB, user: Student, semester: int | None = None, week: int | None = Query(None, ge=1, le=52), export: bool = False):
    result = timetable_rows(db, user['id'], semester, week)
    if export:
        return csv_file('campushub-timetable.csv', {'name': '课程', 'teacher_name': '教师', 'weekday': '星期', 'room': '教室',
            'start_period': '开始节次', 'end_period': '结束节次', 'start_week': '开始周', 'end_week': '结束周'}, result)
    return result


@router.get('/grades')
def grades(db: DB, user: Student, semester: int | None = None, export: bool = False):
    result = grade_rows(db, user['id'], semester)
    if export:
        return csv_file('campushub-grades.csv', {'semester_name': '学期', 'code': '课程编号', 'name': '课程',
            'credits': '学分', 'score': '分数', 'gpa': '绩点'}, result)
    total = sum(row['credits'] for row in result)
    return {'items': result, 'credits': total,
            'average': round(sum(row['score'] * row['credits'] for row in result) / total, 2) if total else None,
            'gpa': round(sum(row['gpa'] * row['credits'] for row in result) / total, 2) if total else None,
            'scale': scalar(db, "SELECT value FROM system_settings WHERE key='gpa_scale'"),
            'trend': rows(db, '''SELECT s.name,round(sum(g.score*g.credits)/sum(g.credits),2) average
                FROM v_published_grades g JOIN semesters s ON s.id=g.semester_id WHERE g.student_id=:id
                GROUP BY s.id,s.name,s.start_date ORDER BY s.start_date''', id=user['id'])}
