#!/bin/sh
set -eu
unset MIGRATION_DATABASE_URL BOOTSTRAP_ADMIN_USERNAME BOOTSTRAP_ADMIN_PASSWORD
exec uvicorn app.main:app --host :: --port "${PORT:-8000}" --workers 2 --proxy-headers --forwarded-allow-ips '*'
