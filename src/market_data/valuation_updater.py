"""估值数据更新器（prod）—— 独立于回测基建。

存储：`data/market_data/valuation/{YYYYMMDD}.parquet`，一天一文件，内含全市场主板股。

字段（tushare `daily_basic` 原字段）：
- trade_date, ts_code, symbol, close
- pe, pe_ttm, pb, ps, ps_ttm, dv_ratio, dv_ttm
- total_mv, circ_mv, turnover_rate, turnover_rate_f, volume_ratio
- total_share, float_share, free_share

一个脚本覆盖三种场景：
- 全新 → 拉近 `max_lookback_days` 个交易日
- 日常增量 → 补缺口
- 隔多日恢复 → 自动补齐（上限 max_lookback_days）

数据源：tushare pro（TUSHARE_TOKEN 从 .env 读）。
限流：5s/call（tushare 文档推荐）。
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
from typing import Optional

import pandas as pd
import tushare as ts
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = _PROJECT_ROOT / "data" / "market_data" / "valuation"
TRADE_CAL_FILE = _PROJECT_ROOT / "data" / "market_data" / "trade_cal.parquet"  # 由 kline_updater 维护
LAST_UPDATE_FILE = DATA_DIR / "_last_update.txt"
PROGRESS_FILE = DATA_DIR / "_progress.json"
LOCK_FILE = DATA_DIR / "_update.lock"

MAX_LOOKBACK_DAYS = 750  # 3 年 ≈ 750 交易日，覆盖 PE 分位所需
TUSHARE_INTERVAL_SEC = 5.0
MAIN_BOARD_PREFIXES = ("00", "60")
PROGRESS_UPDATE_EVERY = 5

_last_tushare_call_ts = 0.0
_pro = None


class UpdateInProgressError(RuntimeError):
    """已有更新任务在运行，拒绝重复触发。"""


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
                raise UpdateInProgressError("已有 valuation 更新任务在运行")
        else:
            import fcntl
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                raise UpdateInProgressError("已有 valuation 更新任务在运行")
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


def _load_token() -> str:
    token = os.getenv("TUSHARE_TOKEN")
    if token:
        return token
    env_path = _PROJECT_ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("TUSHARE_TOKEN="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("TUSHARE_TOKEN 未设置（检查 .env 或环境变量）")


def _get_pro():
    global _pro
    if _pro is None:
        ts.set_token(_load_token())
        _pro = ts.pro_api()
    return _pro


def _tushare_rate_limit() -> None:
    global _last_tushare_call_ts
    elapsed = time.time() - _last_tushare_call_ts
    if elapsed < TUSHARE_INTERVAL_SEC:
        time.sleep(TUSHARE_INTERVAL_SEC - elapsed)
    _last_tushare_call_ts = time.time()


def _load_trade_cal() -> list[str]:
    """
    优先读本地 trade_cal.parquet（由 kline_updater 维护）。
    文件不存在时直接从 akshare 拉一次并落盘，确保 valuation_updater 可独立运行。
    """
    if not TRADE_CAL_FILE.exists():
        logger.info("[val_upd] 本地无 trade_cal.parquet，从 akshare 拉一次 ...")
        try:
            import akshare as ak
            df = ak.tool_trade_date_hist_sina()
            df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")
            df = df[["trade_date"]]
            TRADE_CAL_FILE.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(TRADE_CAL_FILE, index=False)
        except Exception as e:
            logger.error(f"[val_upd] 拉交易日历失败：{e}")
            return []
    df = pd.read_parquet(TRADE_CAL_FILE)
    return sorted(df["trade_date"].astype(str).tolist())


def _latest_trading_day_le_today(cal: list[str]) -> Optional[str]:
    if not cal:
        return None
    today = datetime.now().strftime("%Y%m%d")
    for d in reversed(cal):
        if d <= today:
            return d
    return None


def _out_path(trade_date: str) -> Path:
    return DATA_DIR / f"{trade_date}.parquet"


def _fetch_one_date(trade_date: str) -> pd.DataFrame:
    _tushare_rate_limit()
    return _get_pro().daily_basic(trade_date=trade_date)


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["symbol"] = df["ts_code"].str[:6]
    df["market"] = df["ts_code"].str[7:].str.lower()
    df = df[df["symbol"].str.startswith(MAIN_BOARD_PREFIXES)]
    return df


def _update_one(trade_date: str) -> str:
    """返回 'ok' / 'skip' / 'empty' / 'fail'。"""
    path = _out_path(trade_date)
    if path.exists():
        return "skip"
    try:
        raw = _fetch_one_date(trade_date)
        if raw is None or raw.empty:
            # 空日落标记，避免反复重试
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            pd.DataFrame({"_empty": [True]}).to_parquet(path, index=False)
            return "empty"
        df = _normalize(raw)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, index=False)
        return "ok"
    except Exception as e:
        logger.error(f"[val_upd] {trade_date} 失败: {type(e).__name__}: {e}")
        return "fail"


def update_all_valuation(max_lookback_days: int = MAX_LOOKBACK_DAYS) -> dict:
    """主入口：按日分片增量/初始化落 valuation。文件锁跨进程防并发。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _exclusive_lock():
        return _run_update(max_lookback_days)


def _run_update(max_lookback_days: int) -> dict:
    logger.info("[val_upd] 读交易日历 ...")
    cal = _load_trade_cal()
    if not cal:
        logger.error("[val_upd] 无交易日历，终止")
        return {"ok": 0, "skip": 0, "empty": 0, "fail": 0, "total": 0, "target_date": ""}

    target_date = _latest_trading_day_le_today(cal)
    if target_date is None:
        return {"ok": 0, "skip": 0, "empty": 0, "fail": 0, "total": 0, "target_date": ""}

    # 需要拉取的日期：target_date 往前 max_lookback_days 个交易日内缺的
    days_le_target = [d for d in cal if d <= target_date]
    window = days_le_target[-max_lookback_days:] if len(days_le_target) >= max_lookback_days else days_le_target
    pending = [d for d in window if not _out_path(d).exists()]
    logger.info(f"[val_upd] 目标日期窗口 {len(window)} 天，待拉 {len(pending)} 天")

    counts = {"ok": 0, "skip": 0, "empty": 0, "fail": 0}
    total = len(pending)
    run_start = time.time()

    def _write_progress(processed: int, current: str, state: str) -> None:
        elapsed = time.time() - run_start
        eta_sec = (elapsed / processed * (total - processed)) if processed > 0 else None
        PROGRESS_FILE.write_text(json.dumps({
            "state": state,
            "target_date": target_date,
            "processed": processed,
            "total": total,
            "percent": round(processed / total * 100, 2) if total else 100.0,
            "current_date": current,
            "counts": {k: counts[k] for k in ("ok", "skip", "empty", "fail")},
            "elapsed_sec": round(elapsed, 1),
            "eta_sec": round(eta_sec, 1) if eta_sec is not None else None,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    counts["skip"] = len(window) - total
    _write_progress(0, "", "running")
    processed = 0

    try:
        for i, d in enumerate(tqdm(pending, desc="val_upd"), start=1):
            status = _update_one(d)
            counts[status] += 1
            processed = i
            if i % PROGRESS_UPDATE_EVERY == 0 or i == total:
                _write_progress(i, d, "running")
    except BaseException as e:
        _write_progress(processed, "", "failed")
        logger.error(f"[val_upd] 中断: {type(e).__name__}: {e}")
        raise

    counts["total"] = total
    counts["target_date"] = target_date
    _write_progress(total, "", "done")

    LAST_UPDATE_FILE.write_text(
        f"target_date={target_date}\nrun_at={datetime.now().isoformat()}\n"
        f"ok={counts['ok']} skip={counts['skip']} empty={counts['empty']} fail={counts['fail']}\n",
        encoding="utf-8",
    )
    logger.info(f"[val_upd] 完成: {counts}")
    return counts


if __name__ == "__main__":
    update_all_valuation()
