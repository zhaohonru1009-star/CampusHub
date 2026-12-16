import json
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, ValidationError

from .admin_catalog import lock_all_semesters
from .auth import Admin, USER_SELECT, create_account, hasher, valid_username
from .db import DB, audit, one, rows, run, scalar
from .enrollment import execute_change, lock_offering, promote
from .files import csv_file, read_table
from .teacher import Announcement, send_announcement

router = APIRouter(prefix='/admin', tags=['系统管理'])


class Account(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=10, max_length=128)
    role: Literal['student', 'teacher', 'admin']
    number: str | None = None
    class_id: int | None = None
    department_id: int | None = None
    email: str | None = Field(default=None, max_length=160)


class AccountUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=160)
    enabled: bool = True
    class_id: int | None = None
    department_id: int | None = None
    eligible: bool = True


class RoleChange(BaseModel):
    role: Literal['student', 'teacher', 'admin']
    number: str | None = Field(default=None, max_length=32)
    class_id: int | None = None
    department_id: int | None = None


class Reset(BaseModel):
    password: str = Field(min_length=10, max_length=128)


class Settings(BaseModel):
    graduation_credits: float = Field(gt=0, le=500)
    gpa_scale: list[tuple[float, float]] = Field(min_length=2, max_length=30)


@router.get('/dashboard')
def dashboard(db: DB, user: Admin):
    stats = one(db, '''SELECT (SELECT count(*) FROM students) students,(SELECT count(*) FROM teachers) teachers,
        (SELECT count(*) FROM courses WHERE NOT archived) courses,(SELECT count(*) FROM course_offerings) offerings,
        (SELECT count(*) FROM enrollments) enrollments,
        (SELECT count(DISTINCT e.student_id) FROM enrollments e JOIN v_offerings o ON o.id=e.offering_id
        WHERE o.is_current AND e.dropped_at IS NULL) active_students,
        (SELECT round(100.0*sum(enrolled)/NULLIF(sum(capacity),0),1) FROM v_offerings WHERE is_current) utilization''')
    return {'stats': stats,
            'popular': rows(db, '''SELECT name,sum(enrolled) total FROM v_offerings WHERE is_current
                GROUP BY course_id,name ORDER BY total DESC,name LIMIT 8'''),
            'departments': rows(db, '''SELECT d.name,(SELECT count(*) FROM v_student_directory s WHERE s.department_id=d.id) students,
                (SELECT count(*) FROM courses c WHERE c.department_id=d.id AND NOT c.archived) courses FROM departments d ORDER BY d.id'''),
            'trend': rows(db, '''SELECT d::date AS day, count(e.id) total FROM generate_series(current_date-13,current_date,interval '1 day') d
                  LEFT JOIN enrollments e ON e.enrolled_at>=d AND e.enrolled_at<d+interval '1 day' GROUP BY d ORDER BY d'''),
            'operations': rows(db, '''SELECT l.id,l.action,l.entity,l.created_at,u.name FROM operation_logs l
                  LEFT JOIN users u ON u.id=l.actor_id ORDER BY l.created_at DESC LIMIT 7''')}


@router.get('/users')
def users(db: DB, user: Admin, q: str = Query('', max_length=100), role: Literal['student', 'teacher', 'admin'] | None = None,
          enabled: bool | None = None, department: int | None = None, page: int = Query(1, ge=1), export: bool = False):
    clause = ''' WHERE (u.name ILIKE :q OR u.username ILIKE :q OR s.student_no ILIKE :q OR t.employee_no ILIKE :q)
        AND (CAST(:role AS text) IS NULL OR r.code=:role) AND (CAST(:enabled AS boolean) IS NULL OR u.enabled=:enabled)
        AND (CAST(:department AS bigint) IS NULL OR d.id=:department)'''
    args = {'q': f'%{q}%', 'role': role, 'enabled': enabled, 'department': department}
    extra = ', t.department_id AS teacher_department_id'
    ordering = ' ORDER BY u.id DESC'
    statement = USER_SELECT.replace(' FROM users', extra + ' FROM users', 1) + clause + ordering
    if export:
        return csv_file('campushub-users.csv', {'username': '用户名', 'name': '姓名', 'role': '角色', 'student_no': '学号',
            'employee_no': '工号', 'email': '邮箱', 'enabled': '启用', 'department_name': '学院'}, rows(db, statement, **args))
    return {'items': rows(db, statement + ' LIMIT 20 OFFSET :offset', offset=(page - 1) * 20, **args),
            'total': scalar(db, 'SELECT count(*) FROM (' + USER_SELECT + clause + ') a', **args)}


@router.post('/users', status_code=201)
def add_user(body: Account, db: DB, user: Admin):
    uid = create_account(db, **body.model_dump())
    audit(db, user['id'], 'user.create', 'users', uid, role=body.role)
    return {'id': uid}


@router.patch('/users/{uid}')
def edit_user(uid: int, body: AccountUpdate, db: DB, user: Admin):
    if uid == user['id'] and not body.enabled:
        raise HTTPException(409, '无法停用当前管理员账号')
    lock_all_semesters(db)
    item = one(db, USER_SELECT + ' WHERE u.id=:id FOR UPDATE OF u', id=uid)
    if not item:
        raise HTTPException(404, '用户不存在')
    run(db, 'UPDATE users SET name=:name,email=:email,enabled=:enabled WHERE id=:id', id=uid, **body.model_dump())
    if item['role'] == 'student':
        run(db, 'UPDATE students SET class_id=:cls,eligible=:eligible WHERE user_id=:id', id=uid, cls=body.class_id, eligible=body.eligible)
    if item['role'] == 'teacher' and body.department_id:
        run(db, 'UPDATE teachers SET department_id=:department WHERE user_id=:id', id=uid, department=body.department_id)
    if not body.enabled:
        run(db, 'DELETE FROM auth_sessions WHERE user_id=:id', id=uid)
    audit(db, user['id'], 'user.update', 'users', uid, enabled=body.enabled)
    return {'ok': True}


@router.put('/users/{uid}/role')
def change_role(uid: int, body: RoleChange, db: DB, user: Admin):
    if uid == user['id']:
        raise HTTPException(409, '无法更改当前管理员账号的角色')
    lock_all_semesters(db)
    item = one(db, USER_SELECT + ' WHERE u.id=:id FOR UPDATE OF u', id=uid)
    if not item:
        raise HTTPException(404, '用户不存在')
    if item['role'] == body.role:
        return {'ok': True}
    if scalar(db, '''SELECT EXISTS(SELECT 1 FROM enrollments WHERE student_id=:id
        UNION ALL SELECT 1 FROM favorites WHERE student_id=:id
        UNION ALL SELECT 1 FROM waitlists WHERE student_id=:id
        UNION ALL SELECT 1 FROM course_offerings WHERE teacher_id=:id)''', id=uid):
        raise HTTPException(409, '该账号已有教务数据，无法变更角色')
    valid_username(item['username'], body.number)
    run(db, 'DELETE FROM students WHERE user_id=:id', id=uid)
    run(db, 'DELETE FROM teachers WHERE user_id=:id', id=uid)
    if body.role == 'student':
        if not body.number or not body.number.isascii() or not body.number.isdigit() or len(body.number) < 6:
            raise HTTPException(422, '学号须为 6–32 位数字')
        run(db, 'INSERT INTO students(user_id,student_no,class_id) VALUES(:id,:n,:class_id)', id=uid, n=body.number, class_id=body.class_id)
    if body.role == 'teacher':
        if not re.fullmatch(r't[0-9]{4,31}', body.number or '') or not body.department_id:
            raise HTTPException(422, '请填写有效工号并选择学院')
        run(db, 'INSERT INTO teachers VALUES(:id,:n,:dep)', id=uid, n=body.number, dep=body.department_id)
    run(db, 'UPDATE user_roles SET role_id=(SELECT id FROM roles WHERE code=:role) WHERE user_id=:id', id=uid, role=body.role)
    run(db, 'DELETE FROM auth_sessions WHERE user_id=:id', id=uid)
    audit(db, user['id'], 'user.role_change', 'users', uid, before=item['role'], after=body.role)
    return {'ok': True}


@router.post('/users/{uid}/reset-password')
def reset(uid: int, body: Reset, db: DB, user: Admin):
    if not scalar(db, 'UPDATE users SET password_hash=:p WHERE id=:id RETURNING id', id=uid, p=hasher.hash(body.password)):
        raise HTTPException(404, '用户不存在')
    run(db, 'DELETE FROM auth_sessions WHERE user_id=:id', id=uid)
    audit(db, user['id'], 'user.password_reset', 'users', uid)
    return {'ok': True}


@router.post('/users/import')
def import_users(db: DB, user: Admin, file: UploadFile):
    records = read_table(file, ('username', 'name', 'password', 'role', 'number'))
    for index, data in records:
        selected = {key: str(data[key]).strip() for key in ('username', 'name', 'password', 'role', 'number') if data.get(key) is not None}
        selected.update({key: data[key] for key in ('class_id', 'department_id', 'email') if data.get(key)})
        if selected.get('role') not in ('student', 'teacher'):
            raise HTTPException(422, f'第 {index} 行角色须为 student 或 teacher')
        try:
            create_account(db, **Account.model_validate(selected).model_dump())
        except (HTTPException, ValidationError) as exc:
            raise HTTPException(422, f'第 {index} 行账号数据无效') from exc
    audit(db, user['id'], 'user.import', 'users', count=len(records))
    return {'count': len(records)}


@router.get('/enrollments')
def enrollment_records(db: DB, user: Admin, status: Literal['all', 'enrolled', 'dropped', 'waiting', 'promoted', 'cancelled', 'ineligible'] = 'all',
                       q: str = Query('', max_length=100), semester: int | None = None, page: int = Query(1, ge=1), export: bool = False):
    source = ''' FROM (SELECT id,student_id,offering_id,enrolled_at created_at,
        CASE WHEN dropped_at IS NULL THEN 'enrolled' ELSE 'dropped' END status FROM enrollments UNION ALL
        SELECT id,student_id,offering_id,created_at,status FROM waitlists) a JOIN v_offerings o ON o.id=a.offering_id
        JOIN v_student_directory s ON s.user_id=a.student_id WHERE (:status='all' OR a.status=:status)
        AND (CAST(:sem AS bigint) IS NULL OR o.semester_id=:sem) AND (s.name ILIKE :q OR s.student_no ILIKE :q OR o.name ILIKE :q)'''
    data = {'status': status, 'q': f'%{q}%', 'sem': semester}
    statement = 'SELECT a.*,s.name,s.student_no,o.name course,o.semester_name' + source + ' ORDER BY a.created_at DESC,a.id DESC'
    if export:
        return csv_file('campushub-enrollments.csv', {'name': '姓名', 'student_no': '学号', 'course': '课程', 'semester_name': '学期',
            'status': '状态', 'created_at': '时间'}, rows(db, statement, **data))
    return {'items': rows(db, statement + ' LIMIT 20 OFFSET :offset', offset=(page - 1) * 20, **data),
            'total': scalar(db, 'SELECT count(*)' + source, **data)}


@router.post('/enrollments/{oid}/{student_id}/{action}')
def adjust_enrollment(oid: int, student_id: int, action: Literal['add', 'drop', 'cancel'], user: Admin):
    return execute_change(user['id'], student_id, oid, action, admin=True)


@router.post('/waitlists/{oid}/promote')
def refill(oid: int, db: DB, user: Admin):
    count = promote(db, lock_offering(db, oid), user['id'])
    audit(db, user['id'], 'waitlist.refill', 'course_offerings', oid, count=count)
    return {'count': count}


@router.get('/system')
def system(db: DB, user: Admin):
    return {'database': one(db, '''SELECT current_setting('server_version') version,pg_database_size(current_database()) size,
                (SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()) connections,
                (SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE') tables'''),
            'settings': {row['key']: row['value'] for row in rows(db, 'SELECT * FROM system_settings')},
            'backups': rows(db, 'SELECT * FROM backup_records ORDER BY created_at DESC LIMIT 100')}


@router.put('/system/settings')
def settings(body: Settings, db: DB, user: Admin):
    scale = body.gpa_scale
    if (list(reversed(sorted(set(score for score, _ in scale)))) != [score for score, _ in scale]
            or scale[-1][0] != 0 or any(not (0 <= score <= 100 and 0 <= point <= 5) for score, point in scale)
            or any(a[1] < b[1] for a, b in zip(scale, scale[1:]))):
        raise HTTPException(422, 'GPA 分段须由高到低、门槛不重复、最后一档从 0 分开始，绩点范围 0–5')
    for key, value in body.model_dump().items():
        run(db, 'UPDATE system_settings SET value=CAST(:value AS jsonb) WHERE key=:key', key=key, value=json.dumps(value))
    audit(db, user['id'], 'settings.update', 'system_settings')
    return {'ok': True}


@router.get('/logs/{kind}')
def logs(kind: Literal['operations', 'logins', 'exceptions'], db: DB, user: Admin, page: int = Query(1, ge=1)):
    joins = {
        'operations': ' FROM operation_logs l LEFT JOIN users u ON u.id=l.actor_id',
        'exceptions': " FROM operation_logs l LEFT JOIN users u ON u.id=l.actor_id WHERE l.action='enrollment.reject'",
        'logins': ' FROM login_logs l LEFT JOIN users u ON u.id=l.user_id',
    }[kind]
    fields = 'l.id,l.user_id,l.success,l.created_at' if kind == 'logins' else 'l.*'
    return {'items': rows(db, f'SELECT {fields},u.name' + joins + ' ORDER BY l.created_at DESC LIMIT 20 OFFSET :offset', offset=(page - 1) * 20),
            'total': scalar(db, 'SELECT count(*)' + joins)}


@router.post('/announcements')
def create_announcement(body: Announcement, db: DB, user: Admin):
    return send_announcement(db, user['id'], body)


@router.patch('/announcements/{aid}')
@router.delete('/announcements/{aid}')
def modify_announcement(aid: int, db: DB, user: Admin, body: Announcement | None = None):
    statement = 'DELETE FROM announcements' if body is None else 'UPDATE announcements SET title=:title,body=:body'
    if not scalar(db, statement + ' WHERE id=:id AND offering_id IS NULL RETURNING id', id=aid, **(body.model_dump() if body else {})):
        raise HTTPException(404, '未找到全校公告')
    audit(db, user['id'], 'announcement.edit' if body else 'announcement.delete', 'announcements', aid)
    return {'ok': True}
