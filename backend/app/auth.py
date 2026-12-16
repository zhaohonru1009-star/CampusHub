import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .db import DB, audit, engine, one, rows, run, scalar

router = APIRouter(prefix='/auth', tags=['账号'])
hasher = PasswordHasher(time_cost=2, memory_cost=32768, parallelism=2)
secret = os.environ.get('JWT_SECRET', '')
COOKIE = 'campushub_session'
lifetime = timedelta(hours=8)
dummy_hash = hasher.hash(os.urandom(32).hex())
USER_SELECT = '''SELECT u.id, u.username, u.name, u.email, u.phone, u.avatar, u.enabled,
 r.code AS role, s.student_no, t.employee_no, s.class_id, s.eligible, c.name AS class_name,
 m.id AS major_id, m.name AS major_name, d.name AS department_name
 FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id
 LEFT JOIN students s ON s.user_id=u.id LEFT JOIN teachers t ON t.user_id=u.id
 LEFT JOIN classes c ON c.id=s.class_id LEFT JOIN majors m ON m.id=c.major_id
 LEFT JOIN departments d ON d.id=COALESCE(m.department_id,t.department_id)'''


class Login(BaseModel):
    identifier: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Registration(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    student_no: str = Field(pattern=r'^[0-9]{6,32}$')
    password: str = Field(min_length=10, max_length=128)
    email: str | None = Field(default=None, max_length=160)


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    avatar: str | None = Field(default=None, max_length=512)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


def secure_cookie(request):
    return os.getenv('COOKIE_SECURE', '1') == '1' or request.url.scheme == 'https'


def verify(password, password_hash):
    try:
        return hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def valid_username(username, number=None):
    username = username.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,63}', username):
        raise HTTPException(422, '用户名须为 3–64 位英文字母、数字、点、下划线或连字符')
    if re.fullmatch(r'[0-9]{6,32}|t[0-9]{4,31}', username) and username != number:
        raise HTTPException(422, '用户名不能占用他人的学号或工号格式')
    return username


def create_account(db, *, username, name, password, role, number=None, class_id=None, department_id=None, email=None):
    if role not in ('student', 'teacher', 'admin'):
        raise HTTPException(422, '角色无效')
    username = valid_username(username, number)
    if not name.strip() or not 10 <= len(password) <= 128:
        raise HTTPException(422, '请输入姓名和 10–128 位密码')
    if role == 'student' and not re.fullmatch('[0-9]{6,32}', number or ''):
        raise HTTPException(422, '学号须为 6–32 位数字')
    if role == 'teacher' and (not re.fullmatch('t[0-9]{4,31}', number or '') or not department_id):
        raise HTTPException(422, '工号须以 t 开头并使用 4–31 位数字，同时选择所属学院')
    user_id = scalar(db, '''INSERT INTO users(username,name,password_hash,email) VALUES(:u,:n,:p,:e)
        ON CONFLICT(username) DO NOTHING RETURNING id''', u=username, n=name.strip(), p=hasher.hash(password), e=email or None)
    if not user_id:
        raise HTTPException(409, '该用户名已被使用')
    run(db, 'INSERT INTO user_roles SELECT :id,id FROM roles WHERE code=:role', id=user_id, role=role)
    if role == 'student':
        run(db, 'INSERT INTO students(user_id,student_no,class_id) VALUES(:id,:number,:cls)', id=user_id, number=number, cls=class_id)
    if role == 'teacher':
        run(db, 'INSERT INTO teachers(user_id,employee_no,department_id) VALUES(:id,:number,:dep)', id=user_id, number=number, dep=department_id)
    return user_id


def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, '请登录后继续')
    try:
        payload = jwt.decode(token, secret, algorithms=['HS256'], issuer='campushub', options={'require': ['exp', 'sub', 'sid']})
        with engine.connect() as db:
            user = one(db, USER_SELECT + ''' JOIN auth_sessions a ON a.user_id=u.id
            WHERE u.id=:uid AND a.id=CAST(:sid AS uuid) AND a.expires_at>now() AND u.enabled''',
            uid=int(payload['sub']), sid=payload['sid'])
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if not user:
        raise HTTPException(401, '登录状态已过期，请重新登录')
    request.state.user_id = user['id']
    return user


User = Annotated[dict, Depends(current_user)]


def role_required(role):
    def check(user: User):
        if user['role'] != role:
            raise HTTPException(403, '当前账号没有访问权限')
        return user
    return check


Student = Annotated[dict, Depends(role_required('student'))]
Teacher = Annotated[dict, Depends(role_required('teacher'))]
Admin = Annotated[dict, Depends(role_required('admin'))]


def private_hash(value):
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


@router.post('/login')
def login(body: Login, request: Request, response: Response, db: DB):
    identifier = body.identifier.strip().lower()
    source = request.client.host if request.client else 'unknown'
    identifier_hash, source_hash = private_hash(identifier), private_hash(source)
    for key in sorted({identifier_hash, source_hash}):
        run(db, 'SELECT pg_advisory_xact_lock(hashtextextended(:key,0))', key=key)
    attempts = one(db, '''SELECT
        (SELECT count(*) FROM login_logs WHERE NOT success AND identifier_hash=:key AND created_at>now()-interval '15 min') account,
        (SELECT count(*) FROM login_logs WHERE NOT success AND source_hash=:source AND created_at>now()-interval '15 min') source''',
        key=identifier_hash, source=source_hash)
    if attempts['account'] >= 8 or attempts['source'] >= 40:
        return JSONResponse({'detail': '尝试次数过多，请 15 分钟后再试'}, status_code=429, headers={'Retry-After': '900'})
    account = one(db, '''SELECT u.id,u.password_hash,u.enabled FROM users u
        LEFT JOIN students s ON s.user_id=u.id LEFT JOIN teachers t ON t.user_id=u.id
        WHERE :login IN (u.username,s.student_no,t.employee_no) ORDER BY u.id LIMIT 1 FOR UPDATE OF u''', login=identifier)
    matches = verify(body.password, account['password_hash'] if account else dummy_hash)
    success = bool(account and account['enabled'] and matches)
    run(db, 'INSERT INTO login_logs(user_id,identifier_hash,source_hash,success) VALUES(:id,:key,:source,:ok)',
        id=account['id'] if account else None, key=identifier_hash, source=source_hash, ok=success)
    if not success:
        return JSONResponse({'detail': '账号或密码错误，或账号已停用'}, status_code=401)
    sid = uuid4()
    expires = datetime.now(timezone.utc) + lifetime
    run(db, 'DELETE FROM auth_sessions WHERE user_id=:id AND expires_at<now()', id=account['id'])
    run(db, 'INSERT INTO auth_sessions VALUES(:sid,:id,:expires,now())', sid=sid, id=account['id'], expires=expires)
    token = jwt.encode({'sub': str(account['id']), 'sid': str(sid), 'exp': expires, 'iss': 'campushub'}, secret, algorithm='HS256')
    response.set_cookie(COOKIE, token, max_age=int(lifetime.total_seconds()), httponly=True, secure=secure_cookie(request), samesite='lax', path='/api')
    return one(db, USER_SELECT + ' WHERE u.id=:id', id=account['id'])


@router.post('/register', status_code=201)
def register(body: Registration, db: DB):
    uid = create_account(db, role='student', number=body.student_no, **body.model_dump(exclude={'student_no'}))
    audit(db, uid, 'student.register', 'users', uid)
    return {'id': uid}


@router.post('/logout')
def logout(request: Request, response: Response, db: DB):
    token = request.cookies.get(COOKIE)
    if token:
        try:
            decoded = jwt.decode(token, secret, algorithms=['HS256'], issuer='campushub')
            run(db, 'DELETE FROM auth_sessions WHERE id=CAST(:sid AS uuid)', sid=decoded['sid'])
        except (jwt.InvalidTokenError, KeyError):
            pass
    response.delete_cookie(COOKIE, path='/api', secure=secure_cookie(request), httponly=True, samesite='lax')
    return {'ok': True}


@router.get('/me')
def me(user: User):
    return user


@router.patch('/me')
def update_profile(body: Profile, db: DB, user: User):
    if not body.name.strip() or (body.email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', body.email)):
        raise HTTPException(422, '姓名或邮箱格式不正确')
    if body.avatar and not body.avatar.startswith('https://'):
        raise HTTPException(422, '头像链接须使用 HTTPS')
    run(db, 'UPDATE users SET name=:name,email=:email,phone=:phone,avatar=:avatar WHERE id=:id', id=user['id'], **body.model_dump())
    audit(db, user['id'], 'profile.update', 'users', user['id'])
    return one(db, USER_SELECT + ' WHERE u.id=:id', id=user['id'])


@router.post('/password')
def change_password(body: PasswordChange, db: DB, user: User):
    password_hash = scalar(db, 'SELECT password_hash FROM users WHERE id=:id FOR UPDATE', id=user['id'])
    if not verify(body.current_password, password_hash):
        raise HTTPException(400, '当前密码错误')
    run(db, 'UPDATE users SET password_hash=:h WHERE id=:id', id=user['id'], h=hasher.hash(body.new_password))
    run(db, 'DELETE FROM auth_sessions WHERE user_id=:id', id=user['id'])
    audit(db, user['id'], 'password.change', 'users', user['id'])
    return {'ok': True}


@router.get('/notifications')
def notifications(db: DB, user: User):
    items = rows(db, '''SELECT n.id,COALESCE(a.title,n.title) title,COALESCE(a.body,n.body) body,n.created_at,n.read_at,a.offering_id
        FROM notifications n LEFT JOIN announcements a ON a.id=n.announcement_id WHERE n.user_id=:id ORDER BY n.created_at DESC LIMIT 100''', id=user['id'])
    return {'items': items, 'unread': scalar(db, 'SELECT count(*) FROM notifications WHERE user_id=:id AND read_at IS NULL', id=user['id'])}


@router.post('/notifications/read')
def read_notifications(db: DB, user: User, notification_id: int | None = None):
    run(db, '''UPDATE notifications SET read_at=now() WHERE user_id=:uid AND read_at IS NULL
        AND (CAST(:nid AS bigint) IS NULL OR id=:nid)''', uid=user['id'], nid=notification_id)
    return {'ok': True}
