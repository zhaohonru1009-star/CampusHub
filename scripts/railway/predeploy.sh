#!/bin/sh
set -eu
: "${MIGRATION_DATABASE_URL:?Missing private database URL}"
: "${POSTGRES_PASSWORD:?Missing CampusHub runtime database password}"
export DATABASE_URL="$MIGRATION_DATABASE_URL"
export APP_DB_PASSWORD="$POSTGRES_PASSWORD"
export SEED_DEMO=0
alembic upgrade head
python -m app.provision
if [ -n "${BOOTSTRAP_ADMIN_USERNAME:-}" ]; then
    : "${BOOTSTRAP_ADMIN_PASSWORD:?Missing initial admin password}"
    python -m app.seed
fi
