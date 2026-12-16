from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, ValidationError

from .auth import Teacher
from .catalog import SCHEDULE_FIELDS, SCHEDULE_JOINS
from .db import DB, audit, one, rows, run, scalar
from .enrollment import lock_offering
from .files import csv_file, read_table

router = APIRouter(prefix='/teacher', tags=['教师'])


class Scores(BaseModel):
    scores: dict[int, Decimal] = Field(min_length=1, max_length=2000)


class Note(BaseModel):
    note: str = Field(max_length=5000)


class Announcement(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=12000)


def owned(db, uid, oid):
    item = one(db, 'SELECT * FROM v_offerings WHERE id=:id AND teacher_id=:uid', id=oid, uid=uid)
    if not item:
        raise HTTPException(404, '找不到本人负责的教学班')
    return item


def send_announcement(db, uid, item, oid=None):
    aid = scalar(db, '''INSERT INTO announcements(author_id,offering_id,title,body)
        VALUES(:uid,:oid,:title,:body) RETURNING id''', uid=uid, oid=oid, **item.model_dump())
    if oid is None:
        run(db, 'INSERT INTO notifications(user_id,announcement_id) SELECT id,:aid FROM users WHERE enabled', aid=aid)
    else:
        run(db, '''INSERT INTO notifications(user_id,announcement_id) SELECT student_id,:aid FROM enrollments
            WHERE offering_id=:oid AND dropped_at IS NULL''', aid=aid, oid=oid)
    audit(db, uid, 'announcement.create', 'announcements', aid)
    return {'id': aid}


def stats_query(db, uid, semester):
    return rows(db, '''SELECT o.id,o.name,o.section,count(g.score) graded, round(avg(g.score),2) average,
        max(g.score) highest,min(g.score) lowest,round(stddev_pop(g.score),2) deviation,
        round(100.0*count(*) FILTER(WHERE g.score>=60)/NULLIF(count(g.score),0),1) pass_rate,
        round(100.0*count(*) FILTER(WHERE g.score>=90)/NULLIF(count(g.score),0),1) excellent_rate,
        count(*) FILTER(WHERE g.score<60) b0, count(*) FILTER(WHERE g.score>=60 AND g.score<70) b1,
        count(*) FILTER(WHERE g.score>=70 AND g.score<80) b2, count(*) FILTER(WHERE g.score>=80 AND g.score<90) b3,
        count(*) FILTER(WHERE g.score>=90) b4
        FROM v_offerings o LEFT JOIN enrollments e ON e.offering_id=o.id AND e.dropped_at IS NULL
        LEFT JOIN grades g ON g.enrollment_id=e.id AND g.published_at IS NOT NULL
        WHERE o.teacher_id=:uid AND CASE WHEN CAST(:sem AS bigint) IS NULL THEN o.is_current ELSE o.semester_id=:sem END
        GROUP BY o.id,o.name,o.section ORDER BY o.name,o.section''', uid=uid, sem=semester)


@router.get('/dashboard')
def dashboard(db: DB, user: Teacher):
    uid = user['id']
    return {'stats': one(db, '''SELECT count(DISTINCT o.id) courses,count(DISTINCT e.student_id) students,
            count(e.id) FILTER(WHERE g.published_at IS NULL) pending FROM v_offerings o
            LEFT JOIN enrollments e ON e.offering_id=o.id AND e.dropped_at IS NULL LEFT JOIN grades g ON g.enrollment_id=e.id
            WHERE o.is_current AND o.teacher_id=:uid''', uid=uid),
            'today': rows(db, f'''SELECT {SCHEDULE_FIELDS},o.name,o.code,o.section FROM v_offerings o JOIN schedules s ON s.offering_id=o.id
            {SCHEDULE_JOINS} WHERE o.is_current AND o.teacher_id=:uid AND s.weekday=extract(isodow FROM current_date)
            AND ((current_date-o.start_date)/7+1) BETWEEN s.start_week AND s.end_week AND current_date>=o.start_date
            ORDER BY s.start_period''', uid=uid), 'analysis': stats_query(db, uid, None)}


@router.get('/offerings')
def teacher_offerings(db: DB, user: Teacher, semester: int | None = None):
    return rows(db, '''SELECT * FROM v_offerings WHERE teacher_id=:id AND
        CASE WHEN CAST(:sem AS bigint) IS NULL THEN is_current ELSE semester_id=:sem END ORDER BY name,section''', id=user['id'], sem=semester)


@router.patch('/offerings/{oid}')
def edit_offering(oid: int, body: Note, db: DB, user: Teacher):
    owned(db, user['id'], oid)
    run(db, 'UPDATE course_offerings SET note=:note WHERE id=:id AND teacher_id=:uid', note=body.note, id=oid, uid=user['id'])
    audit(db, user['id'], 'offering.note', 'course_offerings', oid)
    return {'ok': True}


ROSTER_SELECT = '''SELECT e.id,e.student_id,s.name,s.student_no,s.email,s.class_name,s.major_name,
    g.score,g.published_at,g.updated_at FROM enrollments e JOIN v_student_directory s ON s.user_id=e.student_id
    LEFT JOIN grades g ON g.enrollment_id=e.id WHERE e.offering_id=:id AND e.dropped_at IS NULL'''


@router.get('/offerings/{oid}/roster')
def roster(oid: int, db: DB, user: Teacher, q: str = Query('', max_length=100), export: bool = False):
    owned(db, user['id'], oid)
    items = rows(db, ROSTER_SELECT + ' AND (s.name ILIKE :q OR s.student_no ILIKE :q) ORDER BY s.student_no', id=oid, q=f'%{q}%')
    if export:
        return csv_file('campushub-roster.csv', {'student_no': 'student_no', 'name': '姓名', 'class_name': '行政班',
            'major_name': '专业', 'email': '邮箱', 'score': 'score'}, items)
    return items


def save_scores(db, uid, oid, scores):
    owned(db, uid, oid)
    lock_offering(db, oid)
    owned(db, uid, oid)
    run(db, "SELECT set_config('campushub.actor_id',:uid,true)", uid=str(uid))
    for eid, score in sorted(scores.items()):
        if not score.is_finite() or not 0 <= score <= 100 or score != score.quantize(Decimal('0.01')):
            raise HTTPException(422, '成绩须为 0–100 分，最多两位小数')
        changed = scalar(db, '''INSERT INTO grades(enrollment_id,score)
            SELECT id,:score FROM enrollments WHERE id=:eid AND offering_id=:oid AND dropped_at IS NULL
            ON CONFLICT(enrollment_id) DO UPDATE SET score=excluded.score WHERE grades.published_at IS NULL RETURNING enrollment_id''',
            eid=eid, oid=oid, score=score)
        if not changed:
            raise HTTPException(409, '只能为该教学班的在读学生录入成绩，已发布成绩不可修改')
    audit(db, uid, 'grade.save', 'course_offerings', oid, count=len(scores))
    return {'count': len(scores)}


@router.put('/offerings/{oid}/grades')
def save(oid: int, body: Scores, db: DB, user: Teacher):
    return save_scores(db, user['id'], oid, body.scores)


@router.post('/offerings/{oid}/grades/import')
def import_scores(oid: int, db: DB, user: Teacher, file: UploadFile):
    owned(db, user['id'], oid)
    lookup = {row['student_no']: row['id'] for row in rows(db, ROSTER_SELECT, id=oid)}
    staged = {}
    for index, line in read_table(file, ('student_no', 'score')):
        eid = lookup.get(str(line['student_no']).strip())
        if not eid or eid in staged:
            raise HTTPException(422, f'第 {index} 行学号不存在于名单或已重复')
        staged[eid] = line['score']
    try:
        scores = Scores.model_validate({'scores': staged}).scores
    except ValidationError as exc:
        raise HTTPException(422, '表格中存在无效成绩') from exc
    return save_scores(db, user['id'], oid, scores)


@router.post('/offerings/{oid}/grades/publish')
def publish(oid: int, db: DB, user: Teacher):
    owned(db, user['id'], oid)
    lock_offering(db, oid)
    owned(db, user['id'], oid)
    run(db, "SELECT set_config('campushub.actor_id',:uid,true)", uid=str(user['id']))
    changed = rows(db, '''UPDATE grades g SET published_at=now() FROM enrollments e
        WHERE e.id=g.enrollment_id AND e.offering_id=:id AND e.dropped_at IS NULL AND g.published_at IS NULL
        RETURNING e.student_id''', id=oid)
    if not changed:
        raise HTTPException(409, '没有待发布的成绩草稿')
    for item in changed:
        run(db, "INSERT INTO notifications(user_id,title,body) VALUES(:id,'成绩已发布','请在成绩中心查看最新成绩。')", id=item['student_id'])
    audit(db, user['id'], 'grade.publish', 'course_offerings', oid, count=len(changed))
    return {'count': len(changed)}


@router.get('/offerings/{oid}/grade-logs')
def grade_logs(oid: int, db: DB, user: Teacher):
    owned(db, user['id'], oid)
    return rows(db, '''SELECT l.*,s.student_no,s.name FROM grade_logs l JOIN enrollments e ON e.id=l.enrollment_id
        JOIN v_student_directory s ON s.user_id=e.student_id WHERE e.offering_id=:id ORDER BY l.id DESC LIMIT 100''', id=oid)


@router.get('/analysis')
def analysis(db: DB, user: Teacher, semester: int | None = None):
    return stats_query(db, user['id'], semester)


@router.get('/announcements')
def teacher_announcements(db: DB, user: Teacher):
    return rows(db, '''SELECT a.*,o.name AS course FROM announcements a JOIN v_offerings o ON o.id=a.offering_id
        WHERE a.author_id=:id AND o.teacher_id=:id ORDER BY a.id DESC''', id=user['id'])


@router.post('/offerings/{oid}/announcements')
def create_announcement(oid: int, body: Announcement, db: DB, user: Teacher):
    owned(db, user['id'], oid)
    lock_offering(db, oid)
    owned(db, user['id'], oid)
    return send_announcement(db, user['id'], body, oid)


@router.patch('/announcements/{aid}')
@router.delete('/announcements/{aid}')
def modify_announcement(aid: int, db: DB, user: Teacher, body: Announcement | None = None):
    statement = 'DELETE FROM announcements a' if body is None else 'UPDATE announcements a SET title=:title,body=:body'
    changed = scalar(db, statement + ''' WHERE a.id=:id AND author_id=:uid AND EXISTS(SELECT 1 FROM course_offerings o
        WHERE o.id=a.offering_id AND o.teacher_id=:uid) RETURNING a.id''', id=aid, uid=user['id'], **(body.model_dump() if body else {}))
    if not changed:
        raise HTTPException(404, '未找到该通知')
    audit(db, user['id'], 'announcement.edit' if body else 'announcement.delete', 'announcements', aid)
    return {'ok': True}
