# CampusHub · 高校课程与选课管理系统

CampusHub 面向高校学生、教师和教务管理员。它将课程目录、教学班、排课、选课候补、成绩与校园通知集中到同一站点，业务数据由 PostgreSQL 持久保存。本地开发默认使用 PostgreSQL 16。

## 开始使用

```bash
./scripts/setup-env.sh demo
docker compose up -d --build --wait
```

或运行 `./scripts/start.sh demo`。网站入口为 `http://localhost:8080`，健康接口为 `/api/health`。演示环境文档入口为 `/api/docs`。在 Codespaces 使用 **Ports → 8080 → Open in Browser**。

| 角色 | 登录名 | 本地 `.env` 中的密码键 |
| --- | --- | --- |
| 管理员 | `admin` | `DEMO_ADMIN_PASSWORD` |
| 教师 | `teacher` 或工号 `t10001` | `DEMO_TEACHER_PASSWORD` |
| 学生 | `student` | `DEMO_PASSWORD` |

首次生成 `.env` 时为三个角色分别生成密码。空库初始化读取这些值，旧版配置缺少角色变量时沿用 `DEMO_PASSWORD`。已有数据库的账号密码通过个人中心修改，或由管理员重置。演示凭据供私下使用，其他用户从登录页选择 **注册学生账号**。真实部署由管理员导入名单或分配组织资料。

## 部署与操作

- `docker compose stop` 停止，`docker compose up -d --wait` 恢复服务。命名卷 `campushub_database` 保存数据库。
- `./scripts/backup.sh` 备份，`./scripts/backup.sh --list` 列出文件。
- `./scripts/restore.sh backups/文件.dump campushub_restored` 恢复到一个新库。确认恢复结果后，再按部署文档切换。
- Codespaces 共享由端口拥有者将 8080 可见性调整为 Public，网站仍需要 CampusHub 账号登录。[GitHub 端口转发文档](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)
- 生产环境变量、管理员初始化、原生部署和云端迁移见 [部署与运行指南](docs/16_部署与运行指南.md)。
- Railway 生产站点为 [campus.min1205.xyz](https://campus.min1205.xyz)。更新、启停与异地备份见 [Railway 维护手册](docs/20_Railway生产部署与启停.md)。

## 源码与课程设计

| 目录 | 内容 |
| --- | --- |
| `frontend/` | Vue 3、TypeScript、Pinia、Vue Router、Element Plus、ECharts 和 Playwright |
| `backend/` | FastAPI、SQLAlchemy 2、Pydantic、JWT、Argon2 和 Alembic |
| `database/` | PostgreSQL DDL、视图、函数、触发器、索引、35 项 SQL 案例和性能数据脚本 |
| `scripts/` | 启动、数据库验收、性能对比、备份和恢复 |
| `nginx/` | 单入口代理与生产域名、HTTPS 示例 |
| `railway/` | Railway 生产部署参数、Web 镜像和私网反向代理 |
| `tests/` | 隔离数据库上的 Pytest 集成测试及并发测试 |
| `docs/` | 中文课程设计文档、实测结果与截图 |

入口文档包括 [ER 图](docs/05_ER图.md)、[数据字典](docs/07_数据字典.md)、[事务与并发](docs/11_事务与并发控制.md)、[测试报告](docs/15_系统测试报告.md) 和 [答辩指南](docs/18_课程设计答辩指南.md)。
