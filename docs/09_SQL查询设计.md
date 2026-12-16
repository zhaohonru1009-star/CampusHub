# 09 SQL 查询设计

`database/queries/01_business_queries.sql` 提供 35 项编号案例。01–09 覆盖单表、内外连接、相关子查询及基础聚合。10–17 涵盖窗口排名、`HAVING`、交集、容量利用率、累计学分、冲突、先修条件和 `LAG` 趋势。18–33 覆盖条件统计、FIFO、差集、并集、递归 CTE 和数据完整性审查。34–35 演示更新和删除，脚本最后回滚。

```bash
docker compose exec -T db sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$POSTGRES_DB"' < database/queries/01_business_queries.sql
```

四个数据库视图统一学生组织归属、开课信息、席位和已发布成绩。`missing_prerequisites` 判定往期及格记录，`schedule_intersects` 判定时间与周次是否同时重叠，`score_to_gpa` 读取当前规则。排课、先修环、更新时间和成绩审计由触发器处理。测试报告记录脚本的实际执行状态。

实测在演示库通过 `ON_ERROR_STOP=1` 连续执行全部 35 项，最后回滚了更新和删除演练。容量审查返回 0 条超容量记录，独立学生课表检查返回 0 对时间冲突。
