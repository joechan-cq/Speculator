"""日线数据更新器（prod）—— 独立于回测基建。

存储：`data/market_data/kline/{symbol}.parquet`，一只一文件。

一个脚本覆盖三种场景：
- 全新（本地无文件）→ 拉近 `max_lookback_days` 天
- 日常增量（本地最新 == 昨日交易日）→ 拉 1 天
- 隔多日恢复（本地最新 == T-N）→ 拉 N 天（上限 `max_lookback_days`）

数据源：`ak.stock_zh_a_daily`（新浪，前复权）。
限流：3s/call（本地独立计时，不复用回测的 rate_limiter）。
股票范围：沪深主板 00 + 60。

CLI:
    python -m src.market_data.kline_updater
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


class UpdateInProgressError(RuntimeError):
    """已有更新任务在运行，拒绝重复触发。"""


@contextmanager
def _exclusive_lock():
    """跨进程排他锁。被其他进程持有时立即抛 UpdateInProgressError。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(LOCK_FILE), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        if sys.platform == "win32":
            import msvcrt
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            except OSError:
                os.close(fd)
                raise UpdateInProgressError("已有 kline 更新任务在运行，请等它结束")
        else:
            import fcntl
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                raise UpdateInProgressError("已有 kline 更新任务在运行，请等它结束")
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

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = _PROJECT_ROOT / "data" / "market_data" / "kline"
TRADE_CAL_FILE = _PROJECT_ROOT / "data" / "market_data" / "trade_cal.parquet"  # 供运行时判新鲜度
STOCK_LIST_FILE = _PROJECT_ROOT / "data" / "market_data" / "stock_list.parquet"  # 供前端展示股票名
LAST_UPDATE_FILE = DATA_DIR / "_last_update.txt"
FAILED_FILE = DATA_DIR / "_failed.txt"
PROGRESS_FILE = DATA_DIR / "_progress.json"
LOCK_FILE = DATA_DIR / "_update.lock"  # 跨进程并发锁
PROGRESS_UPDATE_EVERY = 20  # 每处理 N 只写一次进度

MAX_LOOKBACK_DAYS = 30
SINA_INTERVAL_SEC = 3.0
MAIN_BOARD_PREFIXES = ("00", "60")

_last_sina_call_ts = 0.0


def _sina_rate_limit() -> None:
    """限流：确保两次新浪调用间隔 ≥ SINA_INTERVAL_SEC。"""
    global _last_sina_call_ts
    elapsed = time.time() - _last_sina_call_ts
    if elapsed < SINA_INTERVAL_SEC:
        time.sleep(SINA_INTERVAL_SEC - elapsed)
    _last_sina_call_ts = time.time()


def _fetch_stock_list() -> pd.DataFrame:
    """拉所有 A 股列表，只保留沪深主板 00/60。"""
    df = ak.stock_info_a_code_name()
    df = df.rename(columns={"code": "symbol"})
    df["symbol"] = df["symbol"].astype(str).str.zfill(6)
    df = df[df["symbol"].str.startswith(MAIN_BOARD_PREFIXES)].copy()
    df["market"] = df["symbol"].apply(lambda s: "sh" if s.startswith("6") else "sz")
    return df[["symbol", "name", "market"]].reset_index(drop=True)


def _fetch_trade_cal() -> list[str]:
    """返回所有历史交易日（YYYYMMDD 字符串，升序）。"""
    df = ak.tool_trade_date_hist_sina()
    cal = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d").tolist()
    return sorted(cal)


# 盘中触发 updater 的保护 cutoff：15:00 收盘 + 15 分钟同步窗 = 15:15
# 此刻之前，today 的 K 线还没收盘（akshare 返回盘中实时 bar），不能作为 target_date
# 否则会把未收盘 K 线落盘，污染后续信号计算
_WRITER_SAFE_CUTOFF_HOUR = 15
_WRITER_SAFE_CUTOFF_MINUTE = 15


def _latest_trading_day_le_today(trade_cal_sorted: list[str], today: Optional[str] = None) -> str:
    """返回 ≤ today 的最新交易日。

    盘中触发（≤ 15:15）时，若 today 本身是交易日，target 退回到上一个交易日，
    避免拉到未收盘的 today bar 落盘污染本地。
    """
    if today is None:
        today = datetime.now().strftime("%Y%m%d")
    now = datetime.now()
    before_cutoff = (now.hour, now.minute) < (_WRITER_SAFE_CUTOFF_HOUR, _WRITER_SAFE_CUTOFF_MINUTE)
    if before_cutoff and today in trade_cal_sorted:
        # 盘中触发：target 退到上一个交易日
        for d in reversed(trade_cal_sorted):
            if d < today:
                return d
        return trade_cal_sorted[0]
    for d in reversed(trade_cal_sorted):
        if d <= today:
            return d
    return trade_cal_sorted[0]


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """新浪 `stock_zh_a_daily` 原始 df → 项目统一字段。"""
    df = raw.copy()
    df["trade_date"] = pd.to_datetime(df["date"]).dt.strftime("%Y%m%d")
    prev_close = df["close"].shift(1)
    df["change"] = df["close"] - prev_close
    df["pct_change"] = df["change"] / prev_close * 100
    df["amplitude_pct"] = (df["high"] - df["low"]) / prev_close * 100
    df["volume"] = df["volume"] / 100.0
    df["turnover_pct"] = df["turnover"] * 100.0
    df["circulating_market_cap"] = df["outstanding_share"] * df["close"]
    return df[[
        "trade_date", "open", "close", "high", "low",
        "volume", "amount",
        "pct_change", "amplitude_pct", "change",
        "turnover_pct", "outstanding_share", "circulating_market_cap",
    ]]


def _fetch_kline(sina_symbol: str, start: str, end: str) -> pd.DataFrame:
    """限流后调用新浪接口。"""
    _sina_rate_limit()
    return ak.stock_zh_a_daily(
        symbol=sina_symbol, start_date=start, end_date=end, adjust="qfq",
    )


def _path(symbol: str) -> Path:
    return DATA_DIR / f"{symbol}.parquet"


def _detect_gap(
    symbol: str, target_date: str, trade_cal_sorted: list[str], max_lookback: int
) -> Optional[tuple[str, str]]:
    """
    返回需要抓取的 (start_date, end_date) 字符串元组，None 表示 skip。

    - 本地无文件：拉近 max_lookback 个交易日（起点为 target_date 前第 max_lookback 个交易日）
    - 本地最新 >= target_date：skip
    - 本地最新 < target_date：拉 (local_max+1, target_date) 的交易日；若 gap > max_lookback，仅拉最近 max_lookback 天
    """
    path = _path(symbol)
    days_le_target = [d for d in trade_cal_sorted if d <= target_date]
    if not days_le_target:
        return None

    def _lookback_start() -> str:
        if len(days_le_target) >= max_lookback:
            return days_le_target[-max_lookback]
        return days_le_target[0]

    if not path.exists():
        return (_lookback_start(), target_date)

    try:
        existing = pd.read_parquet(path, columns=["trade_date"])
    except Exception as e:
        logger.warning(f"[kline_upd] {symbol} 读本地失败：{e}，按全量重拉")
        return (_lookback_start(), target_date)

    if existing.empty:
        return (_lookback_start(), target_date)

    local_max = str(existing["trade_date"].max())
    if local_max >= target_date:
        return None

    gap_days = [d for d in trade_cal_sorted if local_max < d <= target_date]
    if not gap_days:
        return None
    if len(gap_days) > max_lookback:
        start = gap_days[-max_lookback]
    else:
        start = gap_days[0]
    return (start, target_date)


def _merge_and_write(symbol: str, new_df: pd.DataFrame) -> None:
    """与本地已有数据合并（按 trade_date 去重保留 new 的，排序）后写回。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = _path(symbol)
    if path.exists():
        existing = pd.read_parquet(path)
        merged = pd.concat([existing, new_df], ignore_index=True)
        merged = (
            merged.drop_duplicates(subset=["trade_date"], keep="last")
            .sort_values("trade_date")
            .reset_index(drop=True)
        )
    else:
        merged = new_df.sort_values("trade_date").reset_index(drop=True)
    merged.to_parquet(path, index=False)


def _update_one(
    symbol: str, market: str, target_date: str, trade_cal_sorted: list[str], max_lookback: int
) -> str:
    """返回 'ok' / 'skip' / 'empty' / 'fail'。"""
    gap = _detect_gap(symbol, target_date, trade_cal_sorted, max_lookback)
    if gap is None:
        return "skip"
    start, end = gap
    sina_symbol = f"{market}{symbol}"
    try:
        raw = _fetch_kline(sina_symbol, start, end)
        if raw is None or raw.empty:
            return "empty"
        new_df = _normalize(raw)
        _merge_and_write(symbol, new_df)
        return "ok"
    except Exception as e:
        logger.error(f"[kline_upd] {symbol} 失败：{type(e).__name__}: {e}")
        return "fail"


def update_all_kline(max_lookback_days: int = MAX_LOOKBACK_DAYS) -> dict:
    """
    主入口：对全市场主板股做增量/初始化更新。

    通过文件锁确保**全机器只有一个实例在跑**（防 akshare 限流叠加）。
    任务中途崩溃会在 _progress.json 落 state='failed' 并释放锁。

    Args:
        max_lookback_days: 本地缺口超过此值时，仅拉最近 N 个交易日（上限控制）

    Returns:
        {"ok": int, "skip": int, "empty": int, "fail": int, "total": int, "target_date": str}

    Raises:
        UpdateInProgressError: 已有其他进程/线程/Celery worker 持有锁
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _exclusive_lock():
        return _run_update(max_lookback_days)


def _run_update(max_lookback_days: int) -> dict:
    logger.info("[kline_upd] 拉股票列表 ...")
    stock_list = _fetch_stock_list()
    logger.info(f"[kline_upd] 主板股 {len(stock_list)} 只")

    # 落盘：供前端 API（kline route）查股票名
    try:
        STOCK_LIST_FILE.parent.mkdir(parents=True, exist_ok=True)
        stock_list.to_parquet(STOCK_LIST_FILE, index=False)
    except Exception as e:
        logger.warning(f"[kline_upd] 股票列表落盘失败：{e}（不影响本次更新）")

    logger.info("[kline_upd] 拉交易日历 ...")
    trade_cal = _fetch_trade_cal()
    target_date = _latest_trading_day_le_today(trade_cal)
    logger.info(f"[kline_upd] 目标交易日: {target_date}")

    # 落盘：供运行时 (`market_data._load_trade_cal`) 判定新鲜度
    try:
        TRADE_CAL_FILE.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"trade_date": trade_cal}).to_parquet(TRADE_CAL_FILE, index=False)
    except Exception as e:
        logger.warning(f"[kline_upd] 交易日历落盘失败：{e}（不影响本次更新）")

    counts = {"ok": 0, "skip": 0, "empty": 0, "fail": 0}
    failed_symbols: list[str] = []
    total = len(stock_list)
    run_start = time.time()

    def _write_progress(processed: int, current_symbol: str, state: str = "running") -> None:
        elapsed = time.time() - run_start
        eta_sec = (elapsed / processed * (total - processed)) if processed > 0 else None
        PROGRESS_FILE.write_text(json.dumps({
            "state": state,  # running | done
            "target_date": target_date,
            "processed": processed,
            "total": total,
            "percent": round(processed / total * 100, 2) if total else 0,
            "current_symbol": current_symbol,
            "counts": {k: counts[k] for k in ("ok", "skip", "empty", "fail")},
            "elapsed_sec": round(elapsed, 1),
            "eta_sec": round(eta_sec, 1) if eta_sec is not None else None,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    _write_progress(0, "", "running")

    processed = 0
    try:
        for i, row in enumerate(tqdm(stock_list.itertuples(index=False), total=total, desc="kline_upd"), start=1):
            status = _update_one(row.symbol, row.market, target_date, trade_cal, max_lookback_days)
            counts[status] += 1
            if status == "fail":
                failed_symbols.append(row.symbol)
            processed = i
            if i % PROGRESS_UPDATE_EVERY == 0 or i == total:
                _write_progress(i, row.symbol, "running")
    except BaseException as e:
        # 任何异常（含 KeyboardInterrupt / SystemExit）落 failed 状态，再抛出
        _write_progress(processed, "", "failed")
        logger.error(f"[kline_upd] 中断：{type(e).__name__}: {e}")
        raise

    counts["total"] = total
    counts["target_date"] = target_date
    _write_progress(total, "", "done")

    LAST_UPDATE_FILE.write_text(
        f"target_date={target_date}\nrun_at={datetime.now().isoformat()}\n"
        f"ok={counts['ok']} skip={counts['skip']} empty={counts['empty']} fail={counts['fail']}\n",
        encoding="utf-8",
    )
    if failed_symbols:
        FAILED_FILE.write_text("\n".join(failed_symbols), encoding="utf-8")
        logger.warning(f"[kline_upd] 失败清单已落 {FAILED_FILE}")

    logger.info(f"[kline_upd] 完成: {counts}")
    return counts


if __name__ == "__main__":
    update_all_kline()
