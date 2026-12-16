from alembic import context
from sqlalchemy import text
from app.db import engine

if context.is_offline_mode():
    context.configure(url=engine.url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.begin() as connection:
        connection.execute(text('SELECT pg_advisory_xact_lock(30431,4)'))
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
