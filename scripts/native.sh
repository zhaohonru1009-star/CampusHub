#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
folder=$PWD/.runtime/native
mkdir -p "$folder"
if [[ ${1:-start} == stop ]]; then
  for service in api nginx; do
    if [[ -s "$folder/$service.pid" ]]; then kill "$(cat "$folder/$service.pid")" 2>/dev/null || true; fi
  done
  exit
fi
./scripts/setup-env.sh demo
set -a
source .env
set +a
export POSTGRES_HOST=${NATIVE_POSTGRES_HOST:-127.0.0.1}
export POSTGRES_PORT=${NATIVE_POSTGRES_PORT:-5432}
export PATH="${PG_BINDIR:-/usr/lib/postgresql/16/bin}:$PATH"
command -v psql >/dev/null
command -v nginx >/dev/null
psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -d "$POSTGRES_DB" -U "$POSTGRES_USER" -w -Atc 'SHOW server_version' >/dev/null 2>&1 ||
  PGPASSWORD=$POSTGRES_PASSWORD psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -d "$POSTGRES_DB" -U "$POSTGRES_USER" -w -Atc 'SHOW server_version'
python_cmd=${CAMPUSHUB_PYTHON:-python3.12}
if [[ ! -x "$folder/venv/bin/python" ]]; then "$python_cmd" -m venv "$folder/venv"; fi
"$folder/venv/bin/pip" install -r backend/requirements.txt
(
  cd backend
  "$folder/venv/bin/alembic" upgrade head
  "$folder/venv/bin/python" -m app.provision
  "$folder/venv/bin/python" -m app.seed
  export POSTGRES_USER=campushub_app POSTGRES_PASSWORD=$APP_DB_PASSWORD
  nohup "$folder/venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 --workers 2 --proxy-headers --forwarded-allow-ips 127.0.0.1 > "$folder/api.log" 2>&1 &
  printf '%s\n' "$!" > "$folder/api.pid"
)
(cd frontend && npm ci && npm run build)
cat > "$folder/nginx.conf" <<CONF
pid $folder/nginx.pid;
error_log $folder/nginx.log;
events {}
http {
  include /etc/nginx/mime.types;
  client_body_temp_path $folder/client_body;
  proxy_temp_path $folder/proxy;
  fastcgi_temp_path $folder/fastcgi;
  uwsgi_temp_path $folder/uwsgi;
  scgi_temp_path $folder/scgi;
  include $folder/site.conf;
}
CONF
sed -e 's@/usr/share/nginx/html@'"$PWD"'/frontend/dist@' -e '/resolver 127\.0\.0\.11/d' -e '/set \$backend/d' -e 's@proxy_pass \$backend;@proxy_pass http://127.0.0.1:8000;@' nginx/default.conf > "$folder/site.conf"
nginx -p "$folder" -c "$folder/nginx.conf"
curl --retry 20 --retry-delay 1 --retry-connrefused --fail http://localhost:8080/api/health
