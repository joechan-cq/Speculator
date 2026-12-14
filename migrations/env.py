"""
Alembic 迁移环境配置

- 从项目 config 读取 DB 路径（而不是 alembic.ini 里的静态 URL）
- 启用 SQLite batch mode（ALTER 操作必须）
- compare_type / compare_server_default 开启，提升 autogenerate 精度
- 导入所有 ORM 模型，让 Base.metadata 包含完整表定义
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context

# 让 migrations/ 能 import src.*
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from config import get_config  # noqa: E402
from src.storage.base import Base  # noqa: E402

# 导入所有 ORM 模型，触发注册到 Base.metadata
# 新增模型模块时，在这里加 import（autogenerate 才能发现）
from src.storage import task as _task_models  # noqa: F401, E402
from src.storage import agent_session as _agent_session_models  # noqa: F401, E402

alembic_config = context.config

# 不调用 fileConfig：alembic.ini 的 [loggers] 会 disable_existing_loggers=True，
# 把项目的 services_logger 等打掉；项目有自己的日志体系，不复用 alembic 的。

# URL 解析：优先用调用方显式指定的 attributes["db_url_override"]（system_init
# 对两个 DB 轮流跑迁移时就是这样切换目标库），否则统一用项目 config 的 DB 路径。
# alembic.ini 里的 sqlalchemy.url 仅作 Alembic CLI 的 placeholder，不被信任。
_url_override = alembic_config.attributes.get("db_url_override")
if _url_override:
    alembic_config.set_main_option("sqlalchemy.url", _url_override)
else:
    _app_config = get_config()
    _db_path = Path(_app_config.database.path)
    if not _db_path.is_absolute():
        _db_path = _PROJECT_ROOT / _db_path
    alembic_config.set_main_option("sqlalchemy.url", f"sqlite:///{_db_path}")

target_metadata = Base.metadata


def _include_object(obj, name, type_, reflected, compare_to):
    """
    autogenerate 过滤器：

    - 忽略 DB 里存在但 ORM 未声明的表（daily_memos / pnl_snapshots / decisions
      等遗留子系统表），避免 autogenerate 反复建议 DROP。
    - 仅忽略"所属表也不在 metadata"的孤立索引；ORM 管理的表里有意删掉的索引
      仍然要被 autogenerate 发现并生成 drop_index。
    """
    if type_ == "table" and reflected and compare_to is None:
        return False
    if type_ == "index" and reflected and compare_to is None:
        parent_table = getattr(obj, "table", None)
        parent_name = getattr(parent_table, "name", None)
        if parent_name and parent_name not in target_metadata.tables:
            return False
    return True


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL 不执行。"""
    url = alembic_config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
        compare_server_default=True,
        include_object=_include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：直接对 DB 执行。"""
    connectable = engine_from_config(
        alembic_config.get_section(alembic_config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,          # SQLite 的 ALTER 走复制表重建
            compare_type=True,              # 类型变更也要生成迁移
            compare_server_default=True,    # 默认值变更也要生成迁移
            include_object=_include_object, # 忽略遗留表/索引
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
