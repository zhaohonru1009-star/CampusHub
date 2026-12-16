#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -e .env ]]; then
  chmod 600 .env
  if ! grep -q '^APP_DB_PASSWORD=' .env; then
    printf '\nAPP_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" >> .env
  fi
  printf '.env 已存在，保留现有配置。\n'
  exit 0
fi
umask 077
mode=${1:-production}
case "$mode" in demo|production) ;; *) printf '用法：%s [demo|production]\n' "$0" >&2; exit 2;; esac
seed=0
docs=0
if [[ "$mode" == demo ]]; then seed=1; docs=1; fi
{
  printf 'POSTGRES_DB=campushub\nPOSTGRES_USER=campushub\nPOSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)"
  printf 'APP_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)"
  printf 'JWT_SECRET=%s\nDEMO_PASSWORD=%s\n' "$(openssl rand -hex 48)" "$(openssl rand -hex 12)"
  printf 'DEMO_TEACHER_PASSWORD=%s\nDEMO_ADMIN_PASSWORD=%s\n' "$(openssl rand -hex 18)" "$(openssl rand -hex 24)"
  printf 'SEED_DEMO=%s\nENABLE_API_DOCS=%s\nCOOKIE_SECURE=1\nBIND_HOST=0.0.0.0\n' "$seed" "$docs"
} > .env
chmod 600 .env
printf '配置已写入 .env，文件权限 600。\n'
