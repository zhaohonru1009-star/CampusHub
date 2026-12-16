"""使用已经迁移的独立数据库测量实际选课服务。"""
import json
import os
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException
from sqlalchemy.exc import DBAPIError

from app.db import engine, run, scalar
from app.enrollment import change, execute_change


def fixture():
    with engine.begin() as db:
        year = scalar(db, 'INSERT INTO academic_years(start_year) VALUES(2090) RETURNING id')
        sem = scalar(db, '''INSERT INTO semesters(academic_year_id,term,name,start_date,end_date,is_current,credit_limit,enrollment_start,enrollment_end)
            VALUES(:y,1,'并发',current_date,current_date+120,true,6,now()-interval '1 day',now()+interval '1 day') RETURNING id''', y=year)
        dept = scalar(db, "INSERT INTO departments(code,name) VALUES('TEST','并发学院') RETURNING id")
        building = scalar(db, "INSERT INTO buildings(name) VALUES('并发楼') RETURNING id")
        run(db, "INSERT INTO classrooms(building_id,room,capacity) SELECT :bid,i::text,150 FROM generate_series(1,2) i", bid=building)
        run(db, "INSERT INTO users(username,name,password_hash) SELECT 'load_'||i,'压测学生'||i,'disabled-fixture' FROM generate_series(1,130) i")
        records = run(db, "SELECT id FROM users WHERE username LIKE 'load_%' ORDER BY id").scalars().all()
        run(db, "INSERT INTO students(user_id,student_no) SELECT id, (290000+id)::text FROM users WHERE username LIKE 'load_%'")
        run(db, "INSERT INTO users(username,name,password_hash) VALUES('load_teacher_first','压测教师甲','x'),('load_teacher_second','压测教师乙','x')")
        run(db, "INSERT INTO teachers(user_id,employee_no,department_id) SELECT id,'t'||(95000+id)::text,:dep FROM users WHERE username LIKE 'load_teacher%'", dep=dept)
        teachers = run(db, 'SELECT user_id FROM teachers ORDER BY user_id').scalars().all()
        room_id = scalar(db, 'SELECT min(id) FROM classrooms')
        offerings = []
        for i, cap in enumerate([10, 12, 10, 10, 10, 10, 10]):
            crs = scalar(db, "INSERT INTO courses(code,name,department_id,kind,credits) VALUES(:code,:name,:dep,'必修',:credits) RETURNING id", code=f'LOAD{i}',name=f'并发课程{i}',dep=dept,credits=3 if i in (3,4) else 4 if i in (5,6) else 2)
            oid = scalar(db, "INSERT INTO course_offerings(course_id,semester_id,teacher_id,section,capacity) VALUES(:c,:s,:t,'01',:cap) RETURNING id",c=crs,s=sem,t=teachers[i%2 if i not in (3,4) else i-3],cap=cap)
            offerings.append(oid)
            if i in (3,4,5,6):
                run(db, '''INSERT INTO schedules(offering_id,classroom_id,weekday,start_period,end_period,start_week,end_week)
                    VALUES(:o,:r,:weekday,1,2,1,12)''',o=oid,r=room_id+(i==4),weekday=1 if i in (3,4) else i-3)
    return records, offerings


def parallel(label, commands):
    gate = threading.Barrier(len(commands))
    def task(command):
        gate.wait(timeout=15)
        action, student, offering = command
        try:
            return execute_change(student, student, offering, action)['status']
        except HTTPException as exc:
            return str(exc.detail)
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(commands)) as pool:
        results = Counter(pool.map(task, commands))
    print(json.dumps({'scenario':label,'requests':len(commands),'elapsed_ms':round((time.perf_counter()-start)*1000,2),'replies':results}, ensure_ascii=False))
    return results


def count(oid, status='enrolled'):
    with engine.connect() as db:
        return scalar(db, 'SELECT enrolled FROM v_offering_capacity WHERE id=:id' if status=='enrolled' else "SELECT count(*) FROM waitlists WHERE offering_id=:id AND status='waiting'", id=oid)


def main():
    if not os.environ.get('POSTGRES_DB','').startswith('campushub_tmp_'):
        raise RuntimeError('并发测试必须使用一次性隔离数据库')
    students, o = fixture()
    result = parallel('1：100 人抢 10 个名额', [('add', student, o[0]) for student in students[:100]])
    assert result == {'enrolled':10,'waiting':90} and (count(o[0]),count(o[0],'waiting'))==(10,90)
    result = parallel('2：同一学生重复提交 20 次', [('add',students[101],o[1])]*20)
    assert result == {'enrolled':1,'本学期已选此课程':19} and count(o[1])==1
    for student in students[:10]:
        execute_change(student,student,o[2],'add')
    for student in students[10:15]:
        execute_change(student,student,o[2],'add')
    result = parallel('3：并发加选和退选', [('drop',student,o[2]) for student in students[:5]]+[('add',student,o[2]) for student in students[15:35]])
    assert result == {'dropped':5,'waiting':20} and (count(o[2]),count(o[2],'waiting'))==(10,20)
    with engine.connect() as db:
        promoted = run(db,"SELECT student_id FROM waitlists WHERE status='promoted' AND offering_id=:oid ORDER BY id",oid=o[2]).scalars().all()
        assert promoted==students[10:15]
        assert scalar(db,'SELECT count(*) FROM v_offering_capacity WHERE remaining<0')==0
    start=time.perf_counter()
    try:
        with engine.begin() as db:
            pending = change(db, students[102], students[102], o[1], 'add')
            assert pending['status'] == 'enrolled'
            rolled_back_id = pending['id']
            run(db, 'SELECT 1/0')
    except DBAPIError as exc:
        assert exc.orig.sqlstate=='22012'
    else:
        raise AssertionError('未触发预期错误')
    assert count(o[1])==1
    with engine.connect() as db:
        assert scalar(db, "SELECT count(*) FROM enrollments WHERE id=:id", id=rolled_back_id) == 0
        assert scalar(db, """SELECT count(*) FROM operation_logs WHERE action='enrollment.add'
            AND entity='enrollments' AND entity_id=:id""", id=rolled_back_id) == 0
    print(json.dumps({'scenario':'4：事务中分母为零','elapsed_ms':round((time.perf_counter()-start)*1000,2),'sqlstate':'22012','enrollment_rolled_back':True,'audit_rolled_back':True},ensure_ascii=False))
    result=parallel('5a：同一学生并发选择时间冲突课程',[('add',students[-1],oid) for oid in o[3:5]])
    assert result=={'enrolled':1,'该教学班与已选课程时间冲突':1} and sum(count(oid) for oid in o[3:5])==1
    result=parallel('5b：同一学生并发选择超学分课程',[('add',students[-2],oid) for oid in o[5:7]])
    assert result=={'enrolled':1,'选课后将超过学期学分上限':1} and sum(count(oid) for oid in o[5:7])==1
    print('全部并发断言通过。')


if __name__=='__main__':
    main()
