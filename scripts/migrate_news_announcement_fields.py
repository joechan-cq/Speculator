#!/usr/bin/env python3
"""
迁移脚本：news 表新增公告相关字段

新增列：
  announcement_type VARCHAR(50)          — 公告细分类型（如 '业绩预告' / '回购进展情况'）
  importance_level  INTEGER DEFAULT 1    — 规则打的重要性档位：1=低 / 2=中 / 3=高
                                           （与 LLM 打的 importance_score 浮点字段物理分开）
  news_category     VARCHAR(20) DEFAULT 'regular'
                                         — 大类：'regular'(新闻) / 'announcement'(交易所公告)

新增索引：
  idx_news_category_importance_publish  — 支持 agent 筛选 WHERE news_category=? AND importance_level>=?
  idx_news_announcement_type            — 支持按公告类型查询

使用：
    python scripts/migrate_news_announcement_fields.py [db_path]
    默认 db_path = data/speculator.db

要求：SQLite >= 3.2 (ALTER TABLE ADD COLUMN 支持)，幂等，可重复运行。
"""
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).parent.parent / "data" / "speculator.db"

NEW_COLUMNS = [
    ("announcement_type", "VARCHAR(50)", None),
    ("importance_level",  "INTEGER",     "1"),
    ("news_category",     "VARCHAR(20)", "'regular'"),
]

NEW_INDEXES = [
    ("idx_news_category_importance_publish",
     "CREATE INDEX IF NOT EXISTS idx_news_category_importance_publish "
     "ON news(news_category, importance_level, publish_time)"),
    ("idx_news_announcement_type",
     "CREATE INDEX IF NOT EXISTS idx_news_announcement_type "
     "ON news(announcement_type)"),
]


def migrate(db_path: Path) -> None:
    if not db_path.exists():
        print(f"[skip] 数据库不存在：{db_path}")
        return

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.execute("PRAGMA table_info(news)")
    existing_cols = {row[1] for row in cur.fetchall()}
    if not existing_cols:
        print(f"[skip] news 表不存在（首次运行会由 SQLAlchemy 自动建）")
        conn.close()
        return

    print(f"当前 news 表已有 {len(existing_cols)} 列")

    added_cols = []
    for col_name, col_type, default in NEW_COLUMNS:
        if col_name in existing_cols:
            print(f"  [skip] 列已存在：{col_name}")
            continue
        default_clause = f" DEFAULT {default}" if default is not None else ""
        sql = f"ALTER TABLE news ADD COLUMN {col_name} {col_type}{default_clause}"
        try:
            cur.execute(sql)
            added_cols.append(col_name)
            print(f"  [add]  {col_name} {col_type}{default_clause}")
        except sqlite3.OperationalError as e:
            print(f"  [err]  {col_name}: {e}")
            raise

    for idx_name, idx_sql in NEW_INDEXES:
        try:
            cur.execute(idx_sql)
            print(f"  [idx]  {idx_name} (IF NOT EXISTS)")
        except sqlite3.OperationalError as e:
            print(f"  [err]  {idx_name}: {e}")
            raise

    conn.commit()

    cur.execute("PRAGMA table_info(news)")
    final_cols = [row[1] for row in cur.fetchall()]
    print(f"\n迁移后 news 表列数：{len(final_cols)}")
    print(f"新增列：{added_cols if added_cols else '（无 —— 已是最新）'}")

    conn.close()


if __name__ == "__main__":
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB
    print(f"目标数据库：{db_path.resolve()}")
    migrate(db_path)
    print("Done.")
