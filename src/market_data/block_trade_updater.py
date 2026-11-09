"""大宗交易数据更新器（prod）—— 独立于回测基建。

**只缓存"近一月活跃汇总榜"**（`ak.stock_dzjy_hygtj(symbol='近一月')`）：
按股票维度统计上榜次数、溢折价、后续涨幅等，直接服务 7.1 一票否决
`discount_count ≥ 20 & premium_ratio < -5% & premium_count == 0`。

存储：`data/market_data/block_trade/active_latest.parquet`（单文件，含"刷新时间"元字段）。

数据源：akshare `stock_dzjy_hygtj`（东财）。
股票范围：沪深主板 00 + 60。
"""
from __future__ import annotations

import json
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd

from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = _PROJECT_ROOT / "data" / "market_data" / "block_trade"
ACTIVE_FILE = DATA_DIR / "active_latest.parquet"
LAST_UPDATE_FILE = DATA_DIR / "_last_update.txt"
PROGRESS_FILE = DATA_DIR / "_progress.json"
LOCK_FILE = DATA_DIR / "_update.lock"

MAIN_BOARD_PREFIXES = ("00", "60")


class UpdateInProgressError(RuntimeError):
    pass


@contextmanager
def _exclusive_lock():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(LOCK_FILE), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        if sys.platform == "win32":
            import msvcrt
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except OSError:
                os.close(fd)
                raise UpdateInProgressError("已有 block_trade 更新任务在运行")
        else:
            import fcntl
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                raise UpdateInProgressError("已有 block_trade 更新任务在运行")
        os.ftruncate(fd, 0)
        os.write(fd, f"pid={os.getpid()} started_at={datetime.now().isoformat()}\n".encode())
        try:
            yield
        finally:
            if sys.platform == "win32":
                try:
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            else:
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
    finally:
        try:
            LOCK_FILE.unlink(missing_ok=True)
        except Exception:
            pass


def _write_progress(state: str, msg: str = "", counts: dict | None = None) -> None:
    PROGRESS_FILE.write_text(json.dumps({
        "state": state,
        "message": msg,
        "counts": counts or {},
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def update_block_trade_active() -> dict:
    """主入口：拉"近一月活跃汇总榜"落到单个 parquet。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _exclusive_lock():
        return _run_update()


def _run_update() -> dict:
    logger.info("[blk_upd] 拉大宗交易活跃榜（近一月）...")
    _write_progress("running", "fetching")
    start = time.time()
    try:
        df = ak.stock_dzjy_hygtj(symbol="近一月")
    except BaseException as e:
        _write_progress("failed", str(e))
        logger.error(f"[blk_upd] 拉取失败: {e}")
        raise

    if df is None or df.empty:
        logger.warning("[blk_upd] 活跃榜为空")
        pd.DataFrame({"_empty": [True]}).to_parquet(ACTIVE_FILE, index=False)
        _write_progress("done", "empty", {"total": 0})
        return {"total": 0, "fetched_at": datetime.now().isoformat()}

    df = df.copy()
    # 规范字段
    df["symbol"] = df["证券代码"].astype(str).str.zfill(6)
    df["name"] = df["证券简称"].astype(str)
    df = df[df["symbol"].str.startswith(MAIN_BOARD_PREFIXES)].reset_index(drop=True)

    # 落盘
    df.to_parquet(ACTIVE_FILE, index=False)
    elapsed = time.time() - start

    LAST_UPDATE_FILE.write_text(
        f"fetched_at={datetime.now().isoformat()}\n"
        f"total={len(df)}\nelapsed_sec={elapsed:.1f}\n",
        encoding="utf-8",
    )
    _write_progress("done", "ok", {"total": len(df)})
    logger.info(f"[blk_upd] 完成：{len(df)} 只主板股，耗时 {elapsed:.1f}s")
    return {"total": len(df), "fetched_at": datetime.now().isoformat(), "elapsed_sec": elapsed}


if __name__ == "__main__":
    update_block_trade_active()
