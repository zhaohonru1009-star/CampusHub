from datetime import date, datetime, time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, ValidationError

from .auth import Admin
from .db import DB, audit, one, rows, run, scalar
from .enrollment import lock_offering, promote
from .files import read_table

router = APIRouter(prefix='/admin', tags=['教务管理'])


class Fields(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, str_min_length=1)


class Department(Fields):
    code: str
    name: str


class Major(Department):
    department_id: int


class Class(Department):
    major_id: int
    intake_year: int


class AcademicYear(Fields):
    start_year: int


class Semester(Fields):
    name: str
    academic_year_id: int
    term: int
    start_date: date
    end_date: date
    is_current: bool = False
    credit_limit: Decimal = Decimal(24)
    enrollment_start: datetime
    enrollment_end: datetime


class Building(Fields):
    name: str


class Classroom(Fields):
    building_id: int
    room: str
    capacity: int


class Period(Fields):
    starts_at: time
    ends_at: time


class Course(Department):
    department_id: int
    kind: Literal['必修', '选修', '通识']
    credits: Decimal
    description: str = ''
    archived: bool = False
    prerequisite_ids: list[int] = []
    major_ids: list[int] = []


class Offering(Fields):
    course_id: int
    semester_id: int
    teacher_id: int
    section: str
    capacity: int
    eligible_major_id: int | None = None
    note: str = ''


class Schedule(Fields):
    offering_id: int
    classroom_id: int
    weekday: int
    start_period: int
    end_period: int
    start_week: int
    end_week: int


TABLES = {
    'departments': Department, 'majors': Major, 'classes': Class, 'academic_years': AcademicYear,
    'semesters': Semester, 'buildings': Building, 'classrooms': Classroom, 'periods': Period,
    'courses': Course, 'course_offerings': Offering, 'schedules': Schedule,
}
LABELS = {
    'departments': 'name', 'majors': 'name', 'classes': 'name', 'academic_years': 'start_year::text',
    'semesters': 'name', 'buildings': 'name', 'classrooms': "(SELECT name FROM buildings WHERE id=t.building_id) || ' ' || room",
    'periods': "'第 ' || id || ' 节'", 'courses': "code || ' · ' || name",
    'course_offerings': "(SELECT name FROM courses WHERE id=t.course_id) || ' · ' || section || ' · ' || (SELECT name FROM semesters WHERE id=t.semester_id)",
    'schedules': "'教学班 #' || offering_id || ' · 星期 ' || weekday",
}


def table_for(name):
    if name not in TABLES:
        raise HTTPException(404, '未找到管理数据表')
    return name


def validate(table, body):
    try:
        data = TABLES[table].model_validate(body).model_dump()
    except ValidationError as exc:
        first = exc.errors()[0]
        raise HTTPException(422, f"字段 {first['loc'][0]} 格式不正确") from exc
    if table == 'semesters' and (data['enrollment_start'].tzinfo is None or data['enrollment_end'].tzinfo is None):
        raise HTTPException(422, '选课时间必须包含时区')
    return data


def lock_all_semesters(db):
    run(db, 'SELECT id FROM semesters ORDER BY id FOR UPDATE')


def write_catalog(db, table, body, rid=None):
    if table == 'periods' and rid is None:
        raise HTTPException(422, '新增节次时请指定节次编号')
    data = validate(table, body)
    relations = (data.pop('prerequisite_ids'), data.pop('major_ids')) if table == 'courses' else None
    if table in ('semesters', 'classrooms', 'periods', 'courses', 'course_offerings', 'schedules'):
        lock_all_semesters(db)
    old = one(db, f'SELECT * FROM {table} WHERE id=:id', id=rid) if rid is not None else None
    if rid is not None and not old and table != 'periods':
        raise HTTPException(404, '记录不存在')
    if table == 'semesters' and data['is_current']:
        run(db, 'UPDATE semesters SET is_current=false WHERE is_current AND id IS DISTINCT FROM CAST(:id AS bigint)', id=rid)
    if table == 'periods':
        if scalar(db, '''SELECT EXISTS(SELECT 1 FROM periods WHERE id<>:id AND
              ((id < :id AND ends_at>:starts_at) OR (id > :id AND starts_at<:ends_at)))''', id=rid, **data):
            raise HTTPException(409, '节次时间必须递增且不能重叠')
        if not old:
            data['id'] = rid
    if table == 'classrooms' and old and scalar(db, '''SELECT EXISTS(SELECT 1 FROM schedules s JOIN course_offerings o ON o.id=s.offering_id
            WHERE s.classroom_id=:id AND o.capacity>:capacity)''', id=rid, capacity=data['capacity']):
        raise HTTPException(409, '教室新容量小于已有教学班容量')
    if table == 'courses' and old and data['credits'] != old['credits'] and scalar(db, '''SELECT EXISTS(SELECT 1 FROM enrollments e
            JOIN course_offerings o ON o.id=e.offering_id WHERE o.course_id=:id)''', id=rid):
        raise HTTPException(409, '已有选课历史的课程不能变更学分，请新增课程版本')
    if table == 'schedules':
        targets = {data['offering_id']}
        if old:
            targets.add(old['offering_id'])
        if scalar(db, 'SELECT EXISTS(SELECT 1 FROM enrollments WHERE offering_id=ANY(:ids) AND dropped_at IS NULL)', ids=list(targets)):
            raise HTTPException(409, '教学班已有有效选课，无法改动排课')
    if table == 'course_offerings' and old:
        scheduled = scalar(db, 'SELECT EXISTS(SELECT 1 FROM schedules WHERE offering_id=:id)', id=rid)
        if data['semester_id'] != old['semester_id'] or data['course_id'] != old['course_id']:
            if scheduled or scalar(db, 'SELECT EXISTS(SELECT 1 FROM enrollments WHERE offering_id=:id UNION ALL SELECT 1 FROM waitlists WHERE offering_id=:id)', id=rid):
                raise HTTPException(409, '已有安排或选课历史的教学班不能变更课程或学期')
        if scalar(db, '''SELECT EXISTS(SELECT 1 FROM schedules s JOIN classrooms c ON c.id=s.classroom_id
            WHERE s.offering_id=:id AND c.capacity<:cap)''', id=rid, cap=data['capacity']):
            raise HTTPException(409, '教学班容量超过已排教室容量')
        if scalar(db, 'SELECT enrolled FROM v_offering_capacity WHERE id=:id', id=rid) > data['capacity']:
            raise HTTPException(409, '教学班容量不能低于已选人数')
        if scheduled and data['teacher_id'] != old['teacher_id'] and scalar(db, '''SELECT EXISTS(SELECT 1 FROM schedules a
            JOIN schedules b ON schedule_intersects(a,b) JOIN course_offerings o ON o.id=b.offering_id
            WHERE a.offering_id=:id AND b.offering_id<>:id AND o.semester_id=:sem AND o.teacher_id=:teacher)''',
            id=rid, sem=data['semester_id'], teacher=data['teacher_id']):
            raise HTTPException(409, '该教师在已排时段有其他教学任务')
    if old:
        assignments = ','.join(f'{key}=:{key}' for key in data)
        run(db, f'UPDATE {table} SET {assignments} WHERE id=:rid', rid=rid, **data)
    else:
        columns = ','.join(data)
        placeholders = ','.join(f':{key}' for key in data)
        rid = scalar(db, f'INSERT INTO {table} ({columns}) VALUES({placeholders}) RETURNING id', **data)
    if relations is not None:
        for related_table, key, ids in [('course_prerequisites', 'prerequisite_id', relations[0]), ('course_majors', 'major_id', relations[1])]:
            run(db, f'DELETE FROM {related_table} WHERE course_id=:id', id=rid)
            if ids:
                run(db, f'INSERT INTO {related_table}(course_id,{key}) SELECT :id,unnest(CAST(:ids AS bigint[]))', id=rid, ids=sorted(set(ids)))
    return rid, old


@router.get('/options')
def options(db: DB, user: Admin):
    return {**{table: rows(db, f'SELECT t.id,{LABELS[table]} label FROM {table} t ORDER BY label') for table in TABLES},
            'teachers': rows(db, '''SELECT t.user_id id,u.name || ' · ' || t.employee_no label FROM teachers t
                JOIN users u ON u.id=t.user_id ORDER BY u.name''')}


@router.get('/catalog/{table}')
def listing(table: str, db: DB, user: Admin, q: str = Query('', max_length=100), page: int = Query(1, ge=1)):
    table_for(table)
    extra = ''
    if table == 'courses':
        extra = ''',ARRAY(SELECT prerequisite_id FROM course_prerequisites p WHERE p.course_id=t.id) prerequisite_ids,
                    ARRAY(SELECT major_id FROM course_majors m WHERE m.course_id=t.id) major_ids'''
    clause = f' FROM {table} t WHERE ({LABELS[table]}) ILIKE :query'
    params = {'query': f'%{q.strip()}%', 'offset': (page - 1) * 20}
    return {'items': rows(db, f'SELECT t.*,{LABELS[table]} label' + extra + clause + ' ORDER BY t.id DESC LIMIT 20 OFFSET :offset', **params),
            'total': scalar(db, 'SELECT count(*)' + clause, **params)}


@router.post('/catalog/{table}', status_code=201)
def create(table: str, body: dict, db: DB, user: Admin):
    table_for(table)
    if table == 'periods' and 'id' in body:
        rid = body.pop('id')
        if isinstance(rid, bool) or not isinstance(rid, int) or not 1 <= rid <= 24:
            raise HTTPException(422, '节次编号须为 1 至 24 的整数')
        if scalar(db, 'SELECT EXISTS(SELECT 1 FROM periods WHERE id=:id)', id=rid):
            raise HTTPException(409, '节次编号已存在')
    else:
        rid = None
    rid, _ = write_catalog(db, table, body, rid)
    audit(db, user['id'], 'catalog.create', table, rid)
    return {'id': rid}


@router.put('/catalog/{table}/{rid}')
def update(table: str, rid: int, body: dict, db: DB, user: Admin):
    table_for(table)
    rid, old = write_catalog(db, table, body, rid)
    if table == 'course_offerings' and old and int(body['capacity']) > old['capacity']:
        promote(db, lock_offering(db, rid), user['id'])
    audit(db, user['id'], 'catalog.update', table, rid)
    return {'id': rid}


@router.delete('/catalog/{table}/{rid}')
def remove(table: str, rid: int, db: DB, user: Admin):
    table_for(table)
    lock_all_semesters(db)
    if table == 'courses':
        found = scalar(db, 'UPDATE courses SET archived=true WHERE id=:id RETURNING id', id=rid)
    else:
        if table == 'schedules' and scalar(db, '''SELECT EXISTS(SELECT 1 FROM schedules s JOIN enrollments e
            ON e.offering_id=s.offering_id WHERE s.id=:id AND e.dropped_at IS NULL)''', id=rid):
            raise HTTPException(409, '教学班已有有效选课，无法移除其排课')
        found = scalar(db, f'DELETE FROM {table} WHERE id=:id RETURNING id', id=rid)
    if not found:
        raise HTTPException(404, '未找到记录')
    audit(db, user['id'], 'catalog.archive' if table == 'courses' else 'catalog.delete', table, rid)
    return {'ok': True}


@router.post('/courses/import')
def import_courses(db: DB, user: Admin, file: UploadFile):
    records = read_table(file, ('code', 'name', 'department_id', 'kind', 'credits'))
    for index, body in records:
        fields = {key: body[key] for key in ('code', 'name', 'department_id', 'kind', 'credits')}
        if body.get('description'):
            fields['description'] = body['description']
        try:
            write_catalog(db, 'courses', fields)
        except HTTPException as exc:
            raise HTTPException(exc.status_code, f'第 {index} 行：{exc.detail}') from exc
    audit(db, user['id'], 'course.import', 'courses', count=len(records))
    return {'count': len(records)}
