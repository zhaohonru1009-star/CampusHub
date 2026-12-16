import os
import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .auth import create_account, hasher
from .db import audit, engine, run, scalar

DEPARTMENTS = ['计算机与人工智能学院', '数学与统计学院', '经济与管理学院', '外国语学院', '交通运输学院', '智能制造学院', '人文与社会科学学院', '建筑与设计学院']
MAJORS = [
    (0, '计算机科学与技术'), (0, '软件工程'), (0, '人工智能'), (0, '数据科学与大数据技术'),
    (1, '数学与应用数学'), (1, '应用统计学'), (2, '金融学'), (2, '工商管理'), (2, '管理科学'),
    (3, '英语'), (3, '法语'), (4, '交通工程'), (4, '物流管理'), (5, '机械工程'), (5, '自动化'),
    (5, '车辆工程'), (6, '汉语言文学'), (6, '社会学'), (7, '建筑学'), (7, '视觉传达设计'),
]
CORE = [
    ('高等数学',1),('线性代数',1),('概率论与数理统计',1),('数据库系统原理',0),('数据结构',0),('操作系统',0),
    ('计算机网络',0),('Python程序设计',0),('人工智能导论',0),('机器学习',0),('运筹学',2),('最优化方法',1),
    ('交通规划',4),('现代物流',4),('金融学原理',2),('大学英语',3),('法语',3),('软件工程',0),('算法设计与分析',0),
    ('计算机组成原理',0),('Web应用开发',0),('数据可视化',0),('离散数学',1),('数值分析',1),('应用回归分析',1),
    ('管理学原理',2),('微观经济学',2),('宏观经济学',2),('公司理财',2),('跨文化交际',3),('英语学术写作',3),
    ('城市公共交通',4),('供应链管理',4),('货运组织',4),('工程制图',5),('机械设计',5),('控制工程基础',5),
    ('机器人学',5),('现代汉语',6),('社会调查方法',6),('城市社会学',6),('传播学概论',6),('建筑设计基础',7),
    ('设计史',7),('版式设计',7),('色彩构成',7),('公共空间设计',7),('数字影像',7),('科技文献检索',6),('工程伦理',5),
]
MORE = [
    '编译原理','网络安全基础','软件测试','分布式系统','云计算基础','数据仓库','图像处理','自然语言处理','人机交互','计算机图形学',
    '人工智能伦理','高级语言程序设计','移动应用开发','计算机视觉','数据库应用实验','信息检索','随机过程','复变函数','数学建模','泛函分析',
    '时间序列分析','统计计算','国际贸易','创业管理','行为经济学','风险管理','会计学','财务报表分析','组织行为学','市场营销',
    '英语口译','英语演讲','法语阅读','语言学概论','交通仿真','交通安全','城市轨道交通','配送中心规划','现代检测技术','智能控制',
    '材料力学','电路分析','近现代文学','写作基础','社会心理学','公共管理','建筑材料','数字媒体艺术','景观设计','交互设计',
]
SURNAMES = '赵钱孙李周吴郑王冯陈蒋沈韩杨朱秦许何吕张孔曹华金魏陶姜谢邹喻柏苏潘葛邓段邵唐罗郝严白薛雷宋杜林胡郭程彭梁方卢贺'
NAMES = ('一诺','书言','清禾','宇航','嘉宁','若晴','子安','知行','明轩','雨桐','昱辰','可欣','亦舟','思源','映雪','沐晴','泽宇','佳琪','一帆','承远')


def demo_passwords():
    student = os.environ['DEMO_PASSWORD']
    return {
        'student': student,
        'teacher': os.getenv('DEMO_TEACHER_PASSWORD') or student,
        'admin': os.getenv('DEMO_ADMIN_PASSWORD') or student,
    }


def create_demo(db, passwords):
    rng = random.Random(202608)
    zone = ZoneInfo('Asia/Shanghai')
    now = datetime.now(zone)
    monday = now.date() - timedelta(days=now.weekday() + 7 * 6)
    dep = [scalar(db, 'INSERT INTO departments(code,name) VALUES(:code,:name) RETURNING id', code=f'D{i+1:02}', name=name) for i, name in enumerate(DEPARTMENTS)]
    majors = [scalar(db, 'INSERT INTO majors(department_id,code,name) VALUES(:d,:code,:name) RETURNING id', d=dep[d], code=f'M{i+1:02}', name=name) for i, (d,name) in enumerate(MAJORS)]
    classes = [scalar(db, 'INSERT INTO classes(major_id,code,name,intake_year) VALUES(:m,:code,:name,:year) RETURNING id',
        m=majors[i%20], code=f'C{i+1:02}', name=f'{MAJORS[i%20][1]} {i//20+1}班', year=now.year-1) for i in range(30)]
    digests = {role: hasher.hash(passwords[role]) for role in ('student', 'teacher')}
    def demo_user(username, name, role):
        uid = scalar(db, 'INSERT INTO users(username,name,password_hash) VALUES(:u,:n,:h) RETURNING id', u=username, n=name, h=digests[role])
        run(db, 'INSERT INTO user_roles SELECT :id,id FROM roles WHERE code=:role', id=uid, role=role)
        return uid
    admin = create_account(db, username='admin', name='教务管理员', password=passwords['admin'], role='admin')
    teachers = []
    for i in range(50):
        uid = demo_user('teacher' if not i else f'teacher{i+1:03}', '陈思远' if not i else SURNAMES[i]+NAMES[i%20], 'teacher')
        run(db, 'INSERT INTO teachers VALUES(:id,:number,:d)', id=uid, number=f't{10001+i}', d=dep[i%8]); teachers.append(uid)
    students = []
    for i in range(500):
        uid = demo_user('student' if not i else f'student{i+1:03}', '林晓彤' if not i else SURNAMES[i%len(SURNAMES)]+NAMES[i//len(SURNAMES)], 'student')
        run(db, 'INSERT INTO students(user_id,student_no,class_id) VALUES(:id,:number,:c)', id=uid, number=f'{now.year-1}{i+1:06}', c=classes[i%30]); students.append(uid)
    courses = []
    for i, (name, d) in enumerate(CORE + [(name, min(7, i//7)) for i, name in enumerate(MORE)]):
        prefix = ['CS','MA','EC','FL','TR','EN','HU','DE'][d]
        description = f'《{name}》采用课堂讲授、案例研讨与实践练习相结合的教学方式。课程通过阶段练习与期末考核评价学习成果，帮助学生掌握本学科核心概念及其应用。'
        uid = scalar(db, '''INSERT INTO courses(code,name,department_id,kind,credits,description)
            VALUES(:code,:name,:d,:kind,:credits,:desc) RETURNING id''', code=f'{prefix}{101+i}', name=name,d=dep[d],
            kind=['必修','必修','选修','通识'][i%4], credits=[3,2,3.5,3,4,3][i%6], desc=description)
        courses.append(uid)
        for j, (department, _) in enumerate(MAJORS):
            if department == d or (i%4 == 3 and j%3 == 0):
                run(db, 'INSERT INTO course_majors VALUES(:c,:m)', c=uid, m=majors[j])
    # 专门给当前无历史成绩的课程设置先修，基础演示选课不受影响。
    run(db, 'INSERT INTO course_prerequisites VALUES(:c,:p)', c=courses[71], p=courses[3])
    rooms = []
    for name in ['知行楼','博学楼','明德楼','工程实训楼','外语楼']:
        bid = scalar(db, 'INSERT INTO buildings(name) VALUES(:n) RETURNING id', n=name)
        rooms.extend(scalar(db, 'INSERT INTO classrooms(building_id,room,capacity) VALUES(:b,:r,:c) RETURNING id', b=bid, r=str(101+i), c=[60,80,100,120,160][i%5]) for i in range(10))
    offerings = []
    for term_index in range(3):
        start = monday - timedelta(weeks=25*(2-term_index))
        ay = start.year if start.month >= 7 else start.year-1
        year = scalar(db, 'INSERT INTO academic_years(start_year) VALUES(:y) ON CONFLICT(start_year) DO UPDATE SET start_year=excluded.start_year RETURNING id', y=ay)
        current = term_index == 2
        term = 1 if start.month >= 7 else 2
        sem = scalar(db, '''INSERT INTO semesters(academic_year_id,term,name,start_date,end_date,is_current,enrollment_start,enrollment_end)
            VALUES(:year,:term,:name,:start,:end,:current,:opens,:closes) RETURNING id''', year=year, term=term,
            name=f'{ay}–{ay+1} 学年 · 第{"一" if term==1 else "二"}学期', start=start,end=start+timedelta(weeks=18)-timedelta(days=1), current=current,
            opens=now-timedelta(days=10) if current else datetime.combine(start,time(),zone)-timedelta(days=7),
            closes=now+timedelta(days=60) if current else datetime.combine(start,time(),zone)+timedelta(days=14))
        os_for_term = []
        for i in range(50):
            if current:
                ci = i if i < 46 else i-46
            else:
                ci = (i+25*term_index+40)%100
            uid = scalar(db, '''INSERT INTO course_offerings(course_id,semester_id,teacher_id,section,capacity)
                VALUES(:cid,:sem,:tid,:section,:capacity) RETURNING id''', cid=courses[ci], sem=sem, tid=teachers[i], section='02' if current and i>=46 else '01',
                capacity=20 if current and i in (0,6,12) else [48,55,60,50,45][i%5])
            os_for_term.append(uid)
            slot = i//5
            weekday = (slot//2+min(now.weekday(),4))%5+1
            period = 3 if slot%2 else 5
            run(db, '''INSERT INTO schedules(offering_id,classroom_id,weekday,start_period,end_period,start_week,end_week)
                VALUES(:oid,:room,:day,:period,:last,1,18)''', oid=uid, room=rooms[i%10], day=weekday, period=period,last=period+1)
        offerings.append(os_for_term)
        for i, uid in enumerate(students):
            for index in (i%50,(i+15)%50):
                enrolled = (now-timedelta(days=rng.randint(0,9), minutes=rng.randint(1,700))) if current else datetime.combine(start,time(),zone)+timedelta(days=rng.randint(0,12))
                eid = scalar(db, 'INSERT INTO enrollments(student_id,offering_id,enrolled_at) VALUES(:sid,:oid,:t) RETURNING id', sid=uid, oid=os_for_term[index],t=enrolled)
                if not current:
                    score = min(99,max(48,round(rng.gauss(82,9))))
                    run(db, 'INSERT INTO grades(enrollment_id,score,published_at) VALUES(:id,:score,:time)', id=eid, score=score,time=datetime.combine(start+timedelta(weeks=16),time(),zone))
    for i in (10,11,12):
        run(db, 'INSERT INTO waitlists(student_id,offering_id) VALUES(:sid,:oid)', sid=students[i], oid=offerings[-1][0])
    for i in (3,5,19):
        run(db, 'INSERT INTO favorites VALUES(:sid,:oid,now())', sid=students[0],oid=offerings[-1][i])
    for days, title, body in [(0,'本学期课程调整与补退选安排','本学期补退选已开放，请核对个人课表。如需调整教学班，可通过课程中心办理。'),
            (2,'图书馆开放时间调整通知','教学周期间，图书馆周一至周日开放，请留意各阅览区的预约安排。'),
            (4,'关于学期教学日历的通知','请关注各课程的教学周安排，并以个人课表为准。')]:
        aid = scalar(db, 'INSERT INTO announcements(author_id,title,body,created_at) VALUES(:a,:t,:b,:d) RETURNING id', a=admin,t=title,b=body,d=now-timedelta(days=days))
        run(db, 'INSERT INTO notifications(user_id,announcement_id) SELECT id,:aid FROM users', aid=aid)
    audit(db, admin,'demo.seed','system_settings')
    print('演示数据已初始化：500 名学生、50 名教师、100 门课程、150 个教学班、3000 条选课记录。')


def main():
    cli = os.getenv('BOOTSTRAP_ADMIN_USERNAME')
    with engine.begin() as db:
        run(db, 'SELECT pg_advisory_xact_lock(30431,2)')
        if cli:
            if not scalar(db, 'SELECT EXISTS(SELECT 1 FROM users WHERE username=:name)', name=cli):
                create_account(db, username=cli, name='教务管理员', password=os.environ['BOOTSTRAP_ADMIN_PASSWORD'], role='admin')
            return
        if os.getenv('SEED_DEMO') != '1':
            return
        if scalar(db, 'SELECT EXISTS(SELECT 1 FROM users) OR EXISTS(SELECT 1 FROM departments)'):
            print('现有数据库已有数据，跳过演示初始化。')
            return
        create_demo(db, demo_passwords())


if __name__ == '__main__':
    main()
