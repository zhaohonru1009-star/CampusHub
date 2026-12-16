import logging
import os
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.exc import DBAPIError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import admin, admin_catalog, auth, catalog, student, teacher
from .db import engine, scalar

logger = logging.getLogger(__name__)
docs = os.getenv('ENABLE_API_DOCS', '0') == '1'


@asynccontextmanager
async def lifespan(app):
    if len(auth.secret) < 32:
        raise RuntimeError('JWT_SECRET 至少需要 32 个字符，请运行 scripts/setup-env.sh')
    yield
    engine.dispose()


app = FastAPI(title='CampusHub 高校课程与选课管理系统', version='1.0.0', lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url='/api/openapi.json' if docs else None)
if os.getenv('ALLOWED_HOSTS'):
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=os.environ['ALLOWED_HOSTS'].split(','))
for module in (auth, catalog, student, teacher, admin, admin_catalog):
    app.include_router(module.router, prefix='/api')


@app.middleware('http')
async def same_origin(request: Request, call_next):
    if request.url.path.startswith('/api/') and request.method not in {'GET', 'HEAD', 'OPTIONS'}:
        origin = request.headers.get('origin')
        site = request.headers.get('sec-fetch-site')
        try:
            valid_origin = not origin or urlsplit(origin).netloc.lower() == request.headers.get('host', '').lower()
        except ValueError:
            valid_origin = False
        if site in {'cross-site', 'same-site'} or not valid_origin:
            return JSONResponse({'detail': '请求来源无效'}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    first = exc.errors()[0]
    return JSONResponse({'detail': f"请检查字段 {first['loc'][-1]} 的格式或取值"}, status_code=422)


@app.exception_handler(DBAPIError)
async def database_error(request, exc):
    code = getattr(exc.orig, 'sqlstate', None)
    if code in {'23505', '23503', '23514', '23502', '22001', '22003'}:
        messages = {'23505': '记录已存在，请检查编号或名称', '23503': '数据仍被引用，或关联记录不存在',
                    '23514': '数据违反有效范围或排课约束', '23502': '缺少必填数据', '22001': '字段超过最大长度', '22003': '数值超出有效范围'}
        detail = getattr(exc.orig, 'diag', None)
        primary = detail.message_primary if detail else ''
        return JSONResponse({'detail': primary if primary and primary[0] > '\u3000' else messages[code]}, status_code=409)
    logger.error('数据库请求失败，SQLSTATE=%s 路径=%s', code, request.url.path)
    return JSONResponse({'detail': '数据库暂时不可用，请稍后重试'}, status_code=503)


@app.get('/api/health', tags=['运维'])
def health():
    with engine.connect() as db:
        version = scalar(db, 'SELECT version_num FROM alembic_version')
    return {'status': 'ok', 'database': 'postgresql', 'migration': version}


if docs:
    @app.get('/api/docs', include_in_schema=False)
    def api_docs():
        return HTMLResponse('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>CampusHub API</title>
        <meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/api/docs/style">
        <main><h1>CampusHub API</h1><p><a href="/api/openapi.json">下载 OpenAPI JSON</a></p><div id="endpoints"></div></main>
        <script src="/api/docs/script" defer></script></html>''')

    @app.get('/api/docs/style', include_in_schema=False)
    def docs_style():
        from fastapi.responses import Response
        return Response('body{font:16px system-ui;background:#f6f8fc;color:#142341}main{max-width:900px;margin:50px auto;padding:0 20px}details{background:white;padding:15px;margin:8px 0;border-radius:8px}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{color:#3444ad}', media_type='text/css')

    @app.get('/api/docs/script', include_in_schema=False)
    def docs_script():
        from fastapi.responses import Response
        return Response('''fetch('/api/openapi.json').then(r=>r.json()).then(s=>{const root=document.querySelector('#endpoints');
        for(const [path,methods] of Object.entries(s.paths))for(const [method,def] of Object.entries(methods)){
        const row=document.createElement('details'),label=document.createElement('summary'),content=document.createElement('pre');
        label.textContent=method.toUpperCase()+' '+path+' · '+(def.tags||[]).join(' / ');
        content.textContent=JSON.stringify(def,null,2);row.append(label,content);root.append(row)}
        const schemas=document.createElement('pre');schemas.textContent=JSON.stringify(s.components?.schemas||{},null,2);root.append(schemas)});''', media_type='text/javascript')
