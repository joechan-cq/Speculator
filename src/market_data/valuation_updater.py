"""估值数据更新器（prod）—— 使用 akshare `stock_value_em`。

**不再依赖 tushare**，完全走 akshare 东财 `stock_value_em(symbol)`，
每只股单独一次调用即可拿到全部历史（2000+ 行），覆盖 PE 分位所需的 3 年窗口。

存储：`data/market_data/valuation/{symbol}.parquet`，一只一文件（和 kline 结构一致）。

字段（normalize 后）：
- trade_date (YYYYMMDD)
- close、pct_change
- total_mv、circ_mv（元）
- total_share、float_share（股）
- pe_ttm、pe（静态）、pb、peg、pcf、ps

一个脚本覆盖：全新 → 日常增量 → 隔多日恢复。
限流：3s/call（东财反爬严格）。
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

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = _PROJECT_ROOT / "data" / "market_data" / "valuation"
TRADE_CAL_FILE = _PROJECT_ROOT / "data" / "market_data" / "trade_cal.parquet"
STOCK_LIST_FILE = _PROJECT_ROOT / "data" / "market_data" / "stock_list.parquet"
LAST_UPDATE_FILE = DATA_DIR / "_last_update.txt"
FAILED_FILE = DATA_DIR / "_failed.txt"
PROGRESS_FILE = DATA_DIR / "_progress.json"
LOCK_FILE = DATA_DIR / "_update.lock"

EM_INTERVAL_SEC = 3.0  # 试探性放开，原 5.0；回测基建注释实测 1.5s 必封，3s 为激进值
MAIN_BOARD_PREFIXES = ("00", "60")
PROGRESS_UPDATE_EVERY = 20

_last_em_call_ts = 0.0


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


def _em_rate_limit() -> None:
    global _last_em_call_ts
    elapsed = time.time() - _last_em_call_ts
    if elapsed < EM_INTERVAL_SEC:
        time.sleep(EM_INTERVAL_SEC - elapsed)
    _last_em_call_ts = time.time()


def _load_stock_list() -> list[tuple[str, str]]:
    """返回主板股列表 [(symbol, market), ...]，优先读本地（kline_updater 维护）。
    本地无 → akshare 拉一次并落盘。
    """
    if not STOCK_LIST_FILE.exists():
        logger.info("[val_upd] 本地无 stock_list.parquet，从 akshare 拉一次 ...")
        try:
            df = ak.stock_info_a_code_name()
            df = df.rename(columns={"code": "symbol"})
            df["symbol"] = df["symbol"].astype(str).str.zfill(6)
            df = df[df["symbol"].str.startswith(MAIN_BOARD_PREFIXES)].copy()
            df["market"] = df["symbol"].apply(lambda s: "sh" if s.startswith("6") else "sz")
            df = df[["symbol", "name", "market"]].reset_index(drop=True)
            STOCK_LIST_FILE.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(STOCK_LIST_FILE, index=False)
        except Exception as e:
            logger.error(f"[val_upd] 拉股票列表失败: {e}")
            return []
    df = pd.read_parquet(STOCK_LIST_FILE)
    df = df[df["symbol"].astype(str).str.startswith(MAIN_BOARD_PREFIXES)]
    return list(zip(df["symbol"].astype(str).tolist(), df["market"].astype(str).tolist()))


def _fetch_one(symbol: str) -> pd.DataFrame:
    _em_rate_limit()
    return ak.stock_value_em(symbol=symbol)


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """东财原始字段 → 项目字段。"""
    df = raw.copy()
    df["trade_date"] = pd.to_datetime(df["数据日期"]).dt.strftime("%Y%m%d")
    rename_map = {
        "当日收盘价": "close",
        "当日涨跌幅": "pct_change",
        "总市值": "total_mv",
        "流通市值": "circ_mv",
        "总股本": "total_share",
        "流通股本": "float_share",
        "PE(TTM)": "pe_ttm",
        "PE(静)": "pe",
        "市净率": "pb",
        "PEG值": "peg",
        "市现率": "pcf",
        "市销率": "ps",
    }
    df = df.rename(columns=rename_map)
    for col in ("close", "pct_change", "total_mv", "circ_mv", "total_share",
                "float_share", "pe_ttm", "pe", "pb", "peg", "pcf", "ps"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    # 单位对齐：stock_value_em 的市值字段单位是元 → 转万元
    for col in ("total_mv", "circ_mv"):
        if col in df.columns:
            df[col] = df[col] / 10000.0
    keep = ["trade_date"] + [c for c in rename_map.values() if c in df.columns]
    return df[keep].sort_values("trade_date").reset_index(drop=True)


def _path(symbol: str) -> Path:
    return DATA_DIR / f"{symbol}.parquet"


def _needs_update(symbol: str, latest_td: str) -> bool:
    """本地文件不存在 或 本地最新日期 < 最新交易日 → 需更新。"""
    p = _path(symbol)
    if not p.exists():
        return True
    try:
        df = pd.read_parquet(p, columns=["trade_date"])
        if df.empty:
            return True
        return str(df["trade_date"].max()) < latest_td
    except Exception:
        return True


def _update_one(symbol: str, latest_td: str) -> str:
    """返回 'ok' / 'skip' / 'empty' / 'fail'。"""
    if not _needs_update(symbol, latest_td):
        return "skip"
    try:
        raw = _fetch_one(symbol)
        if raw is None or raw.empty:
            return "empty"
        new_df = _normalize(raw)
        if new_df.empty:
            return "empty"
        path = _path(symbol)
        if path.exists():
            # 合并（避免丢失老数据，虽然 stock_value_em 返回全历史）
            existing = pd.read_parquet(path)
            merged = pd.concat([existing, new_df], ignore_index=True)
            merged = (
                merged.drop_duplicates(subset=["trade_date"], keep="last")
                .sort_values("trade_date")
                .reset_index(drop=True)
            )
        else:
            merged = new_df
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        merged.to_parquet(path, index=False)
        return "ok"
    except Exception as e:
        logger.error(f"[val_upd] {symbol} 失败: {type(e).__name__}: {e}")
        return "fail"


def _latest_trading_day() -> Optional[str]:
    """从本地交易日历读 ≤ 今日的最新交易日。本地无交易日历则 akshare 拉。"""
    if not TRADE_CAL_FILE.exists():
        try:
            df = ak.tool_trade_date_hist_sina()
            df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")
            TRADE_CAL_FILE.parent.mkdir(parents=True, exist_ok=True)
            df[["trade_date"]].to_parquet(TRADE_CAL_FILE, index=False)
        except Exception as e:
            logger.error(f"[val_upd] 无交易日历且无法从 akshare 拉取：{e}")
            return None
    df = pd.read_parquet(TRADE_CAL_FILE)
    cal = sorted(df["trade_date"].astype(str).tolist())
    today = datetime.now().strftime("%Y%m%d")
    for d in reversed(cal):
        if d <= today:
            return d
    return None


def update_all_valuation(max_lookback_days: int = 750) -> dict:
    """主入口：按股票逐只增量/初始化。文件锁跨进程防并发。

    Args:
        max_lookback_days: 兼容旧 signature，当前实现无用（stock_value_em 自动返回全历史）。
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _exclusive_lock():
        return _run_update()


def _run_update() -> dict:
    logger.info("[val_upd] 读交易日历 ...")
    latest_td = _latest_trading_day()
    if latest_td is None:
        return {"ok": 0, "skip": 0, "empty": 0, "fail": 0, "total": 0, "target_date": ""}

    logger.info(f"[val_upd] 目标交易日: {latest_td}")
    pairs = _load_stock_list()
    total = len(pairs)
    logger.info(f"[val_upd] 主板股 {total} 只")

    counts = {"ok": 0, "skip": 0, "empty": 0, "fail": 0}
    failed_syms: list[str] = []
    run_start = time.time()

    def _write_progress(processed: int, current: str, state: str) -> None:
        elapsed = time.time() - run_start
        eta_sec = (elapsed / processed * (total - processed)) if processed > 0 else None
        PROGRESS_FILE.write_text(json.dumps({
            "state": state,
            "target_date": latest_td,
            "processed": processed,
            "total": total,
            "percent": round(processed / total * 100, 2) if total else 100.0,
            "current_symbol": current,
            "counts": {k: counts[k] for k in ("ok", "skip", "empty", "fail")},
            "elapsed_sec": round(elapsed, 1),
            "eta_sec": round(eta_sec, 1) if eta_sec is not None else None,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")

    _write_progress(0, "", "running")
    processed = 0

    try:
        for i, (sym, _mkt) in enumerate(tqdm(pairs, desc="val_upd"), start=1):
            status = _update_one(sym, latest_td)
            counts[status] += 1
            if status == "fail":
                failed_syms.append(sym)
            processed = i
            if i % PROGRESS_UPDATE_EVERY == 0 or i == total:
                _write_progress(i, sym, "running")
    except BaseException as e:
        _write_progress(processed, "", "failed")
        logger.error(f"[val_upd] 中断: {type(e).__name__}: {e}")
        raise

    counts["total"] = total
    counts["target_date"] = latest_td
    _write_progress(total, "", "done")

    LAST_UPDATE_FILE.write_text(
        f"target_date={latest_td}\nrun_at={datetime.now().isoformat()}\n"
        f"ok={counts['ok']} skip={counts['skip']} empty={counts['empty']} fail={counts['fail']}\n",
        encoding="utf-8",
    )
    if failed_syms:
        FAILED_FILE.write_text("\n".join(failed_syms), encoding="utf-8")
        logger.warning(f"[val_upd] 失败清单已落 {FAILED_FILE}")

    logger.info(f"[val_upd] 完成: {counts}")
    return counts


if __name__ == "__main__":
    update_all_valuation()
