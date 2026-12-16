from pathlib import Path

from alembic import op

revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    root = Path(__file__).resolve().parents[3] / 'database'
    for directory, filename in [
        ('schema', '001_initial.sql'), ('indexes', '001_core.sql'), ('views', '001_views.sql'),
        ('functions', '001_business.sql'), ('triggers', '001_integrity.sql'),
    ]:
        op.execute((root / directory / filename).read_text(encoding='utf-8'))


def downgrade():
    raise RuntimeError('此版本包含全部业务数据，请使用备份恢复到隔离数据库。')
