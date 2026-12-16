import json
import os
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, URL, make_url


def database_url():
    configured = os.getenv('DATABASE_URL')
    if configured:
        url = make_url(configured)
        if url.drivername in {'postgres', 'postgresql'}:
            url = url.set(drivername='postgresql+psycopg')
        return url
    return URL.create(
        'postgresql+psycopg', username=os.getenv('POSTGRES_USER', 'campushub'),
        password=os.getenv('POSTGRES_PASSWORD'), host=os.getenv('POSTGRES_HOST', 'db'),
        port=int(os.getenv('POSTGRES_PORT', '5432')), database=os.getenv('POSTGRES_DB', 'campushub'),
    )


engine = create_engine(database_url(), pool_pre_ping=True, pool_size=8, max_overflow=8,
                       isolation_level='READ COMMITTED', connect_args={'options': '-c timezone=Asia/Shanghai -c statement_timeout=20000'})


def get_db():
    with engine.begin() as connection:
        yield connection


DB = Annotated[Connection, Depends(get_db)]


def run(db, sql, **params):
    return db.execute(text(sql), params)


def rows(db, sql, **params):
    return [dict(row) for row in run(db, sql, **params).mappings()]


def one(db, sql, **params):
    row = run(db, sql, **params).mappings().first()
    return dict(row) if row else None


def scalar(db, sql, **params):
    return run(db, sql, **params).scalar()


def audit(db, actor, action, entity, entity_id=None, **detail):
    run(db, '''INSERT INTO operation_logs(actor_id,action,entity,entity_id,detail)
        VALUES(:actor,:action,:entity,:id,CAST(:detail AS jsonb))''',
        actor=actor, action=action, entity=entity, id=entity_id, detail=json.dumps(detail, ensure_ascii=False))
