from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from .auth import Student, User
from .db import DB, audit, engine, one, rows, run, scalar
from .enrollment import execute_change

router = APIRouter(tags=['课程与选课'])

SCHEDULE_FIELDS = '''s.*, b.name || ' ' || cr.room AS room, p.starts_at, ep.ends_at'''
SCHEDULE_JOINS = '''JOIN classrooms cr ON cr.id=s.classroom_id JOIN buildings b ON b.id=cr.building_id
    JOIN periods p ON p.id=s.start_period JOIN periods ep ON ep.id=s.end_period'''


@router.get('/lookups')
def lookups(db: DB, user: User):
    return {
        'departments': rows(db, 'SELECT * FROM departments ORDER BY id'),
        'majors': rows(db, 'SELECT * FROM majors ORDER BY id'),
        'semesters': rows(db, 'SELECT * FROM semesters ORDER BY start_date DESC'),
        'periods': rows(db, 'SELECT * FROM periods ORDER BY id'),
    }


@router.get('/offerings')
def offerings(db: DB, user: User, q: str = Query('', max_length=100), department: int | None = None,
              major: int | None = None, kind: Literal['必修', '选修', '通识'] | None = None,
              credits: float | None = None, weekday: int | None = Query(None, ge=1, le=7),
              period: int | None = Query(None, ge=1, le=24), available: bool = False,
              semester: int | None = None, favorite: bool = False, sort: Literal['code', 'remaining', 'popular', 'credits'] = 'code',
              page: int = Query(1, ge=1), size: int = Query(12, ge=1, le=100)):
    conditions = ["NOT o.archived", 'o.is_current' if semester is None else 'o.semester_id=:semester']
    args = {'semester': semester, 'uid': user['id'], 'size': size, 'offset': (page - 1) * size}
    filters = {
        'department': ('o.department_id=:department', department),
        'major': ('EXISTS(SELECT 1 FROM course_majors m WHERE m.course_id=o.course_id AND m.major_id=:major)', major),
        'kind': ('o.kind=:kind', kind), 'credits': ('o.credits=:credits', credits),
    }
    for key, (clause, value) in filters.items():
        if value is not None:
            conditions.append(clause)
            args[key] = value
    if weekday is not None or period is not None:
        schedule_filter = ['s.offering_id=o.id']
        if weekday is not None:
            schedule_filter.append('s.weekday=:weekday')
            args['weekday'] = weekday
        if period is not None:
            schedule_filter.append(':period BETWEEN s.start_period AND s.end_period')
            args['period'] = period
        conditions.append('EXISTS(SELECT 1 FROM schedules s WHERE ' + ' AND '.join(schedule_filter) + ')')
    if q.strip():
        conditions.append('(o.name ILIKE :query OR o.code ILIKE :query OR o.teacher_name ILIKE :query)')
        args['query'] = f'%{q.strip()}%'
    if available:
        conditions.append('o.remaining > 0')
    if favorite:
        conditions.append('f.student_id IS NOT NULL')
    base = ''' FROM v_offerings o LEFT JOIN favorites f ON f.offering_id=o.id AND f.student_id=:uid WHERE ''' + ' AND '.join(conditions)
    order = {'code': 'o.code', 'remaining': 'o.remaining DESC', 'popular': 'o.enrolled DESC', 'credits': 'o.credits DESC'}[sort]
    items = rows(db, '''SELECT o.*,f.student_id IS NOT NULL AS favorite,
        EXISTS(SELECT 1 FROM enrollments e WHERE e.student_id=:uid AND e.offering_id=o.id AND e.dropped_at IS NULL) AS selected,
        EXISTS(SELECT 1 FROM waitlists w WHERE w.student_id=:uid AND w.offering_id=o.id AND w.status='waiting') AS queued,
        (SELECT string_agg('周' || substr('一二三四五六日',s.weekday,1) || ' ' || s.start_period || '–' || s.end_period || '节', ' / ' ORDER BY s.weekday,s.start_period)
         FROM schedules s WHERE s.offering_id=o.id) AS schedule''' + base + f' ORDER BY {order},o.id LIMIT :size OFFSET :offset', **args)
    return {'items': items, 'total': scalar(db, 'SELECT count(*)' + base, **args)}


@router.get('/offerings/{offering_id}')
def offering(offering_id: int, db: DB, user: User):
    record = one(db, '''SELECT o.*, EXISTS(SELECT 1 FROM favorites f WHERE f.student_id=:uid AND f.offering_id=o.id) AS favorite,
        EXISTS(SELECT 1 FROM enrollments e WHERE e.student_id=:uid AND e.offering_id=o.id AND e.dropped_at IS NULL) AS selected,
        EXISTS(SELECT 1 FROM waitlists w WHERE w.student_id=:uid AND w.offering_id=o.id AND w.status='waiting') AS queued
        FROM v_offerings o WHERE o.id=:id''', id=offering_id, uid=user['id'])
    if not record:
        raise HTTPException(404, '教学班不存在')
    record['schedule'] = rows(db, f'SELECT {SCHEDULE_FIELDS} FROM schedules s {SCHEDULE_JOINS} WHERE s.offering_id=:id ORDER BY s.weekday,s.start_period', id=offering_id)
    record['prerequisites'] = rows(db, '''SELECT c.id,c.name,c.code FROM course_prerequisites p JOIN courses c ON c.id=p.prerequisite_id
        WHERE p.course_id=:id ORDER BY c.code''', id=record['course_id'])
    return record


@router.put('/offerings/{offering_id}/favorite')
def favorite_offering(offering_id: int, db: DB, user: Student, enabled: bool = True):
    if enabled:
        run(db, 'INSERT INTO favorites(student_id,offering_id) VALUES(:sid,:oid) ON CONFLICT DO NOTHING', sid=user['id'], oid=offering_id)
    else:
        run(db, 'DELETE FROM favorites WHERE student_id=:sid AND offering_id=:oid', sid=user['id'], oid=offering_id)
    audit(db, user['id'], 'favorite.update', 'course_offerings', offering_id, enabled=enabled)
    return {'favorite': enabled}


@router.post('/offerings/{offering_id}/enrollment/{action}')
def enrollment(offering_id: int, action: Literal['add', 'drop', 'cancel'], user: Student):
    try:
        return execute_change(user['id'], user['id'], offering_id, action)
    except HTTPException as exc:
        with engine.begin() as db:
            audit(db, user['id'], 'enrollment.reject', 'course_offerings', offering_id, action_requested=action, reason=exc.detail)
        raise


@router.get('/announcements')
def announcements(db: DB, user: User):
    return rows(db, '''SELECT a.*,COALESCE(u.name,'教务处') author,o.name course FROM announcements a
        LEFT JOIN users u ON u.id=a.author_id LEFT JOIN v_offerings o ON o.id=a.offering_id
        WHERE a.offering_id IS NULL OR a.author_id=:id OR EXISTS(SELECT 1 FROM enrollments e
          WHERE e.offering_id=a.offering_id AND e.student_id=:id AND e.dropped_at IS NULL)
        ORDER BY a.created_at DESC LIMIT 50''', id=user['id'])
