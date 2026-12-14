# 数据库迁移（Alembic）

## 日常流程：给表加字段/加索引/新表

1. 改 `src/storage/task.py` 或 `src/storage/agent_session.py` 里的 ORM 类
2. 生成迁移脚本（autogenerate 会 diff ORM 和当前 DB）：
   ```bash
   alembic revision --autogenerate -m "add xxx to yyy"
   ```
3. **人工 review** `migrations/versions/*.py` 新文件，确认 upgrade/downgrade 逻辑正确
4. 提交代码。下次服务启动时 `SystemInitializer.init_database()` 会自动跑 `alembic upgrade head`

## ⚠️ 首次引入 Alembic 时的一次性步骤

之前的 schema 变更靠 `scripts/migrate_*.py` 手动跑。引入 Alembic 后的第一次
部署，服务启动时会把 DB stamp 到 head（假设 DB 已跟上 baseline）。

**如果生产 DB 之前漏跑过任何 `scripts/migrate_*.py`，先手动跑完再启动服务**，
否则 stamp 会把一个落后的 DB 标记成 "已是最新"，后续 Alembic 不会去补字段。
确认方法：对比 `src/storage/task.py` / `agent_session.py` 的 ORM 字段和
生产 DB 的 `PRAGMA table_info(<table>)`。

本次引入涉及的两个 DB：`data/speculator.db` 和 `data/app.db`。

## 原理

- `src/storage/base.py` 的 `Base.metadata` 是 schema 的唯一真源
- `migrations/env.py` 启动时读 `config.database.path`，SQLite 用 batch mode 支持 ALTER
- `include_object` 过滤器忽略 ORM 未声明的遗留表（daily_memos / decisions 等），避免 autogenerate 建议 DROP
- 既有 DB 首次启动：没有 `alembic_version` 表 → auto-stamp 到 head，不重跑 baseline
- 全新 DB 首次启动：`create_all` 建表 → stamp head
- 后续启动：`upgrade head` 应用待执行迁移

## 手动命令

```bash
alembic current               # 当前 DB 版本
alembic history               # 迁移历史
alembic upgrade head          # 升到最新
alembic downgrade -1          # 回退一步
alembic stamp head            # 强制标记为最新（不执行 DDL，用于修复版本错位）
```

## 新建表时的注意事项

启动时 `create_all` 会兜底把 ORM 里新声明的表建出来，Alembic 再 stamp
到 head。这"能跑"，但意味着这张表没有对应的 `op.create_table` revision，
以后想改/删这张表时 Alembic 的历史里找不到它的起点。

**规范做法**：加新表时也要手动跑一次：
```bash
alembic revision --autogenerate -m "add table xxx"
```
autogenerate 会生成 `op.create_table(...)` 的 revision，提交它。后续
所有改动都基于这张 revision 的历史，就算未来迁到 Postgres / 去掉
`create_all` 兜底也不会断档。

## 迁移脚本必须幂等

启动时对"既有但无版本标记"的 DB，会 `stamp baseline → upgrade head`，
把 baseline 之后的所有 revision 跑一遍。如果某个 DB 之前已经手动
跟上过部分变更（例如跑过旧的 `scripts/migrate_*.py`），重跑 `add_column`
会撞上 "column already exists"。

**所有 upgrade / downgrade 都要幂等**——加列前先 `inspect` 当前列集合，
见 `137689ee488c_add_agent_session_log_tracking_columns.py` 的 `_existing_cols` 模式。

## 失败行为

`_run_alembic_upgrade` 默认在迁移失败时只记 ERROR 日志，服务照常启动
（避免 schema 问题让整个服务挂掉）。设环境变量 `ALEMBIC_FAIL_FAST=1`
让失败 raise 出去，被 systemd / docker 感知。

## 不要做

- **不要**手动改已提交的 revision 文件（除非还没在任何环境跑过）
- **不要**跳过 autogenerate 的人工 review，尤其 `drop_*` 操作
- **不要**再写 `scripts/migrate_*.py` 风格的一次性脚本，全部走 Alembic
