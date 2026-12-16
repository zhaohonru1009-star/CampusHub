"""使用迁移账号为运行账号授予最小的应用数据库权限。"""
import os

from psycopg import sql

from .db import engine


def set_role_password(cursor, username, password):
    verifier = cursor.connection.pgconn.encrypt_password(
        password.encode(), username.encode(), b'scram-sha-256',
    ).decode()
    cursor.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(username), sql.Literal(verifier)))


def provision():
    password = os.environ.get('APP_DB_PASSWORD')
    if not password:
        return
    role = sql.Identifier('campushub_app')
    with engine.begin() as db:
        with db.connection.driver_connection.cursor() as cur:
            cur.execute('SELECT pg_advisory_xact_lock(30431,3)')
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname='campushub_app'")
            if not cur.fetchone():
                cur.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE').format(role))
            set_role_password(cur, 'campushub_app', password)
            cur.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(role))
            cur.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}').format(role))
            cur.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(role))
            cur.execute(sql.SQL('REVOKE UPDATE, DELETE ON operation_logs,login_logs,grade_logs FROM {}').format(role))
            cur.execute(sql.SQL('REVOKE INSERT, UPDATE, DELETE ON backup_records,alembic_version,roles FROM {}').format(role))


if __name__ == '__main__':
    provision()
