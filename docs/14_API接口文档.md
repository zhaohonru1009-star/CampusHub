# 14 API 接口文档

统一前缀 `/api`，请求体为 JSON，导入使用 `multipart/form-data` 字段 `file`。大部分列表提供 `items`、`total`，业务失败返回 `detail`。登录设置 Cookie，普通请求保持同源。演示环境可访问 `/api/docs` 和 `/api/openapi.json` 查看全部请求、响应和模型。生产环境可关闭文档。

| 主要入口 | 用途 |
| --- | --- |
| `GET /health` | 连库和迁移连通验证 |
| `POST /auth/register`、`/auth/login`、`/auth/logout` | 注册、登录与退出 |
| `GET/PATCH /auth/me`、`POST /auth/password` | 资料与密码 |
| `GET /auth/notifications`、`POST /auth/notifications/read` | 消息及已读 |
| `GET /lookups`、`/offerings`、`/offerings/{id}` | 课程过滤与详情 |
| `PUT /offerings/{id}/favorite` | 设置收藏状态 |
| `POST /offerings/{id}/enrollment/{add,drop,cancel}` | 选课、退选与取消候补 |
| `GET /student/{dashboard,enrollments,timetable,grades}` | 学生视图，课表和成绩支持 CSV |
| `GET /teacher/{dashboard,offerings,analysis,announcements}` | 教师视图与列表 |
| `GET /teacher/offerings/{id}/roster` | 花名册及成绩导入模板 |
| `PUT /teacher/offerings/{id}/grades` | 按选课编号录入成绩 |
| `POST /teacher/offerings/{id}/grades/{import,publish}` | 批量导入和发布 |
| `POST /teacher/offerings/{id}/announcements` | 发布班级消息 |
| `GET/POST /admin/users`、`PATCH /admin/users/{id}` | 账号列表、创建与修改 |
| `POST /admin/users/{id}/reset-password`、`/admin/users/import` | 重置密码及导入 |
| `GET/POST /admin/catalog/{table}`、`PUT/DELETE /admin/catalog/{table}/{id}` | 教务数据及排课维护 |
| `GET /admin/dashboard`、`/admin/enrollments`、`/admin/system`、`/admin/logs/{kind}` | 管理统计、选课、系统状态与日志 |

`401` 表示会话缺失或失效，`403` 表示角色或请求来源受限，`404` 表示资源不存在或当前资源归属不允许访问，`409` 表示业务冲突，`422` 表示校验失败，`429` 表示登录暂时被限流。

`PUT /admin/users/{id}/role` 支持对尚无教务关联的账号变更角色并撤销旧会话。课程检索的 `weekday` 与 `period` 同时提供时，匹配同一条排课记录。
