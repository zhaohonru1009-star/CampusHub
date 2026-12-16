import os
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.db import engine, scalar
from app.main import app
from app.seed import demo_passwords

DEMO = os.environ.get('DEMO_PASSWORD')


@pytest.fixture(scope='module', autouse=True)
def isolated_database():
    assert os.environ.get('POSTGRES_DB', '').startswith('campushub_tmp_'), 'API 测试须使用隔离数据库'
    assert DEMO


def client(user=None, password=None):
    session = TestClient(app, base_url='https://testserver')
    if user:
        demo_role = 'admin' if user == 'admin' else 'teacher' if user.startswith('teacher') else 'student'
        answer = session.post('/api/auth/login', json={'identifier':user,'password':password or demo_passwords()[demo_role]})
        assert answer.status_code == 200, answer.text
        assert 'HttpOnly' in answer.headers['set-cookie'] and 'Secure' in answer.headers['set-cookie']
    return session


def check(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def test_health_and_registration():
    guest = client()
    assert check(guest.get('/api/health'))['database']=='postgresql'
    check(guest.get('/api/student/dashboard'),401)
    body={'username':'api_student','name':'测试用户','student_no':'29998877','password':'fixture-pass-123','role':'admin'}
    check(guest.post('/api/auth/register',json=body,headers={'Origin':'https://foreign.invalid'}),403)
    check(guest.post('/api/auth/register',json=body),201)
    check(guest.post('/api/auth/register',json=body),409)
    logged=client('29998877','fixture-pass-123')
    assert check(logged.get('/api/auth/me'))['role']=='student'
    assert check(logged.patch('/api/auth/me',json={'name':'测试用户','email':'test@example.invalid'}))['email']=='test@example.invalid'
    check(logged.get('/api/admin/dashboard'),403)
    check(logged.post('/api/auth/password',json={'current_password':'fixture-pass-123','new_password':'fixture-pass-456'}))
    check(logged.get('/api/auth/me'),401)
    changed=client('api_student','fixture-pass-456')
    check(changed.post('/api/auth/logout'));check(changed.get('/api/auth/me'),401)


def test_login_rate_limit():
    guest=client()
    for _ in range(8):
        check(guest.post('/api/auth/login',json={'identifier':'rate_test','password':'wrong'}),401)
    check(guest.post('/api/auth/login',json={'identifier':'rate_test','password':'wrong'}),429)


def test_catalog_selection_drop_and_promotion():
    student=client('student'); guest=client('api_student','fixture-pass-456')
    found=check(student.get('/api/offerings',params={'q':'高等数学'}))
    assert found['total']>=2
    selected=next(row for row in found['items'] if row['selected'])
    detail=check(student.get(f"/api/offerings/{selected['id']}"));assert detail['remaining']==0
    oid=detail['id']
    check(guest.put(f'/api/offerings/{oid}/favorite'));assert check(guest.get('/api/offerings',params={'favorite':True}))['total']==1
    queued=check(guest.post(f'/api/offerings/{oid}/enrollment/add'));assert queued['status']=='waiting'
    check(guest.post(f'/api/offerings/{oid}/enrollment/add'),409)
    check(guest.post(f'/api/offerings/{oid}/enrollment/cancel'))
    result=check(student.post(f'/api/offerings/{oid}/enrollment/drop'));assert result['promoted']==1
    assert check(student.get(f'/api/offerings/{oid}'))['remaining']==0
    assert check(student.get('/api/student/enrollments'))['total']>=6
    assert 'average' in check(student.get('/api/student/grades'))
    assert check(student.get('/api/student/timetable'))
    assert student.get('/api/student/timetable?export=true').headers['content-type'].startswith('text/csv')


def test_teacher_grades_and_announcements():
    teacher=client('teacher'); student=client('student011')
    offerings=check(teacher.get('/api/teacher/offerings'));oid=offerings[0]['id']
    records=check(teacher.get(f'/api/teacher/offerings/{oid}/roster'))
    assert records
    other=check(client('teacher002').get('/api/teacher/offerings'))[0]['id']
    check(teacher.get(f'/api/teacher/offerings/{other}/roster'),404)
    check(student.get(f'/api/teacher/offerings/{oid}/roster'),403)
    eid=records[0]['id']
    check(teacher.put(f'/api/teacher/offerings/{oid}/grades',json={'scores':{str(eid):150}}),422)
    check(teacher.put(f'/api/teacher/offerings/{oid}/grades',json={'scores':{str(eid):87.5}}))
    book=Workbook();sheet=book.active;sheet.append(['student_no','score']);sheet.append([records[0]['student_no'],92]);payload=BytesIO();book.save(payload)
    check(teacher.post(f'/api/teacher/offerings/{oid}/grades/import',files={'file':('grades.xlsx',payload.getvalue())}))
    assert check(teacher.post(f'/api/teacher/offerings/{oid}/grades/publish'))['count']==1
    check(teacher.put(f'/api/teacher/offerings/{oid}/grades',json={'scores':{str(eid):89}}),409)
    assert len(check(teacher.get(f'/api/teacher/offerings/{oid}/grade-logs')))>=3
    assert check(teacher.get('/api/teacher/analysis'))[0]['average']==92
    aid=check(teacher.post(f'/api/teacher/offerings/{oid}/announcements',json={'title':'验收通知','body':'仅发送至当前教学班'}))['id']
    assert any(item['title']=='验收通知' for item in check(student.get('/api/auth/notifications'))['items'])
    check(teacher.patch(f'/api/teacher/announcements/{aid}',json={'title':'更新验收通知','body':'修改后的通知'}))
    check(teacher.delete(f'/api/teacher/announcements/{aid}'))


def test_admin_and_student_isolation():
    admin=client('admin')
    assert check(admin.get('/api/admin/dashboard'))['stats']['students']>=500
    assert check(admin.get('/api/admin/users',params={'q':'林晓彤','role':'student'}))['total']>0
    assert check(admin.get('/api/admin/catalog/departments'))['total']==8
    new={'code':'API101','name':'接口验收课程','department_id':1,'kind':'选修','credits':2}
    cid=check(admin.post('/api/admin/catalog/courses',json=new),201)['id']
    check(admin.put(f'/api/admin/catalog/courses/{cid}',json={**new,'name':'更新后的验收课程'}))
    check(admin.delete(f'/api/admin/catalog/courses/{cid}'))
    records=check(admin.get('/api/admin/catalog/courses',params={'q':'API101'}))['items']
    assert records[0]['archived']
    data=check(admin.get('/api/admin/system'));assert data['database']['version'].startswith('16.')
    one=client('student');two=client('student002')
    assert check(one.get('/api/student/grades'))['items'][0]['student_id'] != check(two.get('/api/student/grades'))['items'][0]['student_id']
    with engine.connect() as db:
        assert scalar(db, 'SELECT count(*) FROM v_offering_capacity WHERE remaining<0') == 0


def test_admin_role_change():
    admin = client('admin')
    fixture = {'username':'role_fixture','name':'角色验收账户','password':'fixture-password','role':'student','number':'29998878'}
    uid = check(admin.post('/api/admin/users', json=fixture), 201)['id']
    old = client('role_fixture','fixture-password')
    check(admin.put(f'/api/admin/users/{uid}/role',json={'role':'teacher','number':'t567899','department_id':1}))
    check(old.get('/api/auth/me'),401)
    new = client('t567899','fixture-password')
    assert check(new.get('/api/auth/me'))['role']=='teacher'
    check(new.get('/api/student/dashboard'),403)


def test_admin_scheduling_conflicts_and_prerequisites():
    admin = client('admin')
    student = client('api_student', 'fixture-pass-456')
    existing = check(admin.get('/api/offerings', params={'q':'高等数学'}))['items'][0]
    base = check(admin.get(f"/api/offerings/{existing['id']}"))['schedule'][0]
    course = {'code':'PRE102','name':'先修验收课程','department_id':1,'kind':'选修','credits':2,
              'prerequisite_ids':[existing['course_id']]}
    course_id = check(admin.post('/api/admin/catalog/courses',json=course),201)['id']
    offering = {'course_id':course_id,'semester_id':existing['semester_id'],'teacher_id':existing['teacher_id'],
                'section':'01','capacity':200}
    oid = check(admin.post('/api/admin/catalog/course_offerings',json=offering),201)['id']
    schedule = {key:base[key] for key in ('classroom_id','weekday','start_period','end_period','start_week','end_week')}
    schedule['offering_id'] = oid
    assert '容量' in check(admin.post('/api/admin/catalog/schedules',json=schedule),409)['detail']
    check(admin.put(f'/api/admin/catalog/course_offerings/{oid}',json={**offering,'capacity':10}))
    assert '排课' in check(admin.post('/api/admin/catalog/schedules',json=schedule),409)['detail']
    check(admin.post('/api/admin/catalog/schedules',json={**schedule,'start_period':9,'end_period':10}),201)
    assert '先修' in check(student.post(f'/api/offerings/{oid}/enrollment/add'),409)['detail']
    check(admin.put(f'/api/admin/catalog/course_offerings/{oid}',json={**offering,'capacity':10,'eligible_major_id':1}))
    assert '专业' in check(student.post(f'/api/offerings/{oid}/enrollment/add'),409)['detail']
    assert any(item['detail']['reason'] for item in check(admin.get('/api/admin/logs/exceptions'))['items'])
