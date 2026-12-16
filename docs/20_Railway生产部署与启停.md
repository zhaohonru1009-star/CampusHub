# Railway 生产部署与启停

## 当前部署

`empathetic-youthfulness` 项目的 `production` 环境已接入 [campus.min1205.xyz](https://campus.min1205.xyz)。Railway 签发和续期 HTTPS 证书。生成域名为 [campushub-web-production-688d45a3.up.railway.app](https://campushub-web-production-688d45a3.up.railway.app)。两个域名上的登录会话分别保存在各自浏览器 Cookie 中。

| 服务 | 访问路径 | 职责 |
| --- | --- | --- |
| `campushub-web` | HTTPS 至 Nginx 8080 | Vue、SPA 路由、同源 `/api/` 反向代理 |
| `campushub-api` | Railway 私网 8000 | FastAPI、会话、角色鉴权、课程和选课服务 |
| `Postgres` | Railway 私网 5432 | 复用既有 PostgreSQL 18 实例与 `postgres-volume` |

生产环境在原有 Postgres 卷上执行 Alembic 迁移。本地 Codespaces 的演示库继续独立运行。正式库初始含系统配置及 `campus-admin` 管理员，课程、学期及组织数据由管理员在真实使用前配置。学生从登录页自助注册，教师账号由管理员创建或导入。

管理员初始密码可从执行部署的 Codespace 私有文件 `.runtime/railway-private/production.env` 中取用，键名为 `BOOTSTRAP_ADMIN_PASSWORD`。文件权限为 `0600`。首次登录后通过个人中心修改密码，并保存到密码管理器。生产 JWT 密钥和数据库应用密码保存在 Railway 的 API 服务变量中。初次管理员引导变量已在 Railway 清空，后续发布继续使用数据库里保存的密码。

## DNS 与入口检查

NamesLink 的 `min1205.xyz` 区域中，`campus` 的 CNAME 指向 `f3m9tysj.up.railway.app`，TTL 可用默认值或 300 秒。Railway 验证用 TXT 的主机记录为 `_railway-verify.campus`。变更域名或迁移服务时，以以下命令返回的 CNAME 目标及 `verification.token` 为准。

```bash
railway domain status campus.min1205.xyz --service campushub-web --environment production
curl -fsS https://campus.min1205.xyz/api/health
```

健康检查应返回 `status` 为 `ok`、数据库为 `postgresql` 及当前迁移版本。生产关闭 `/api/docs` 和 `/api/openapi.json`。仅 Web 服务配置公网域名。API 和 Postgres 的 Public Networking 保持空白，并维持内部 PostgreSQL TLS。 [Railway 域名与证书](https://docs.railway.com/networking/domains/working-with-domains)

## 更新现有部署

从仓库根目录运行。CLI 需登录并连接已有项目和 `production` 环境。

```bash
railway status
python3 scripts/railway/configure.py
railway up --detach --service campushub-api --environment production
python3 scripts/railway/control.py status
```

API 显示 `SUCCESS` 后，再上传 Web 并检查公网健康。

```bash
railway up --detach --service campushub-web --environment production
curl -fsS https://campus.min1205.xyz/api/health
```

`railway/production.json` 管理两个现有应用服务的镜像位置、健康检查和变量引用。配置脚本复用传入项目内的服务，保存应用配置时跳过触发部署。当前发布由已有授权的 Railway CLI 上传源码，GitHub 推送本身不会启动或更新生产。API 预部署命令使用 `MIGRATION_DATABASE_URL` 执行迁移，并创建最小权限运行角色 `campushub_app`。应用进程使用独立 `POSTGRES_PASSWORD`，启动脚本清除其继承的迁移 URL 和管理员引导变量。Railway 中仍需要保留仅供预部署使用的 `MIGRATION_DATABASE_URL` 引用。

## 停止与恢复

```bash
python3 scripts/railway/control.py status
python3 scripts/railway/control.py stop
python3 scripts/railway/control.py resume
```

停机会中断线上访问。`stop` 要求输入项目名确认，按 Web、API、Postgres 顺序停止部署实例。脚本核对 Railway 可重新部署标志和现有数据库卷，将实例 ID 写到本地 `.runtime/railway-stop.json`。恢复按 Postgres、API、Web 顺序重新部署原有发布制品，并检查 HTTPS 健康。脚本调用 Railway 的 `deploymentStop` 与 `deploymentRedeploy`，保持原服务、数据库卷、环境变量和域名配置。停机前先确认站外备份可读，以及 Railway 账户仍具备运行额度。

### 通过 Railway 控制台手动操作

1. 打开 `empathetic-youthfulness` 的 `production` 环境，进入每个服务的 **Deployments**，记下当前成功发布的记录。检查 `Postgres` 的 **Volumes** 中仍有原 `postgres-volume`，并留存最新逻辑备份。
2. 若该发布的菜单显示 **Stop**，依次停止 `campushub-web`、`campushub-api`、`Postgres`，每一步等实例停止再继续。若菜单只有 **Remove**、且希望保留现有发布记录，使用上方的 `control.py stop`。
3. 恢复时，在 `Postgres` 的 **Deployments** 找到刚才的发布记录，打开菜单并点击 **Redeploy**。等发布成功、原卷已挂载后，依次对 `campushub-api` 和 `campushub-web` 做同样操作。每次等待 Railway 健康检查通过。
4. 访问 `https://campus.min1205.xyz/api/health`，然后登录管理员账号，核对业务数据及原域名。控制台 **Settings → Networking** 可复核 `campus.min1205.xyz` 的证书状态。 [Railway 部署操作说明](https://docs.railway.com/deployments/deployment-actions)

恢复出错时运行 `status`，查看失败服务的最新部署日志。若应用部署制品已过期，按上一节从当前仓库重新上传 API 和 Web。Postgres 恢复使用现有服务和原卷，需先在控制台核对挂载点 `/var/lib/postgresql/data`。避免用 `railway down` 管理暂停，该命令会移除部署。避免删除服务、运行环境或卷。 [Railway 部署管理](https://docs.railway.com/deployments/reference) · [railway down](https://docs.railway.com/cli/down)

当前项目使用 Trial。停止实例可停止其运行资源消耗，持久卷仍受试用额度和数据保留规则管控。按照 Railway 当前规则，试用额度到期后 30 天可能清理试用账户的卷，因此应在到期前保存站外备份。切换至 Free 也可能使容器的自定义域名失效。 [Railway 试用说明](https://docs.railway.com/pricing/free-trial) · [Railway Free 计划](https://docs.railway.com/pricing/free-plan)

### 查询用量

```bash
railway usage projects --project empathetic-youthfulness
railway metrics --all --environment production --since 30m
```

第一条显示当前计费周期的按服务累计费用，第二条显示最近 30 分钟的资源观测值。账期与剩余额度可在工作区的 **Usage** 和 **Plans** 中查看。 [Railway 项目用量](https://docs.railway.com/projects/project-usage)

## 站外备份与恢复

在授权的 Railway 账户下登记个人 SSH 公钥，连接现有 `Postgres` 服务生成逻辑备份。以下命令以 `0600` 权限在本地创建备份，先确保进程使用已验证的 Railway SSH 主机密钥。

```bash
umask 077
mkdir -p backups
backup="backups/campushub-production-$(date -u +%Y%m%dT%H%M%SZ).dump"
railway ssh --service Postgres --environment production -- pg_dump -Fc --no-owner --no-privileges > "$backup"
pg_restore --list "$backup"
```

使用 PostgreSQL 18 或更新版本的 `pg_restore`。将备份加密存放在可信站外位置，用隔离环境中的新数据库验证 `pg_restore --exit-on-error --no-owner --no-privileges --dbname=<隔离数据库连接>`。恢复后核对迁移版本、行数及登录，业务切换前再核对权限及一致性。认证密钥和逻辑备份均需要私下保存。 [Railway SSH](https://docs.railway.com/cli/ssh) · [PostgreSQL 逻辑备份](https://www.postgresql.org/docs/current/app-pgdump.html)

## 2026-12-16 部署验收

- 在正式域名使用 Chromium 检查移动端登录、注册页导航及视口，以及桌面管理员登录、驾驶舱和刷新后会话。检查过程中未发现页面异常或意外 API 错误。
- 正式 HTTPS API 验证匿名拦截、角色隔离、跨站请求拦截、安全会话 Cookie、退出失效和生产接口文档关闭。数据库确认 `campushub_app` 没有超管、建库或建角色权限，现有应用连接使用 TLS。
- 生产 `pg_dump` 归档 89,918 字节，`pg_restore --list` 读取 241 项。在无网络、临时内存 PostgreSQL 18 实例完成还原，核对迁移版本 `001_initial`、31 张表、1 条管理员记录。
- 本地隔离 PostgreSQL 测试 7 项通过。并发验收实际确认 100 人抢 10 个名额得到 10 条正式选课和 90 条候补，重复提交、混合加退、异常回滚、时间冲突和超学分检查均通过。
- 正式服务在验收后继续运行。实际停机与恢复验证待所有者批准后进行。
