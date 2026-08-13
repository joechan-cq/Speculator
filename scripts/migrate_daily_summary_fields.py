#!/usr/bin/env python3
"""
迁移脚本：daily_summaries 表字段改名
  total_pnl_amount → daily_pnl_amount
  total_pnl_pct    → daily_pnl_pct

使用：
    python scripts/migrate_daily_summary_fields.py [db_path]
    默认 db_path = data/trading_agent.sqlite

要求：SQLite >= 3.25（支持 ALTER TABLE RENAME COLUMN）
"""
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).parent.parent / "data" / "trading_agent.sqlite"


def migrate(db_path: Path) -> None:
    if not db_path.exists():
        print(f"[skip] 数据库不存在：{db_path}")
        return
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.execute("PRAGMA table_info(daily_summaries)")
    cols = [row[1] for row in cur.fetchall()]
    if not cols:
        print(f"[skip] daily_summaries 表不存在（首次运行会自动建）")
        conn.close()
        return

    print(f"当前 daily_summaries 列：{cols}")

    if "daily_pnl_amount" in cols and "daily_pnl_pct" in cols:
        print("[skip] 已经是新字段名，无需迁移")
        conn.close()
        return

    if "total_pnl_amount" in cols:
        print("[rename] total_pnl_amount → daily_pnl_amount")
        cur.execute("ALTER TABLE daily_summaries RENAME COLUMN total_pnl_amount TO daily_pnl_amount")
    if "total_pnl_pct" in cols:
        print("[rename] total_pnl_pct → daily_pnl_pct")
        cur.execute("ALTER TABLE daily_summaries RENAME COLUMN total_pnl_pct TO daily_pnl_pct")

    conn.commit()
    cur.execute("PRAGMA table_info(daily_summaries)")
    cols = [row[1] for row in cur.fetchall()]
    print(f"迁移后列：{cols}")
    conn.close()
    print("✅ 完成")


if __name__ == "__main__":
    db = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB
    print(f"迁移目标：{db}")
    migrate(db)
