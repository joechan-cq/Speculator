"""止盈信号全窗口回测：遍历 signal_date × 主板股 → 算 exit_score + T+N 收益。

结构与入场 full_window 类似，但打分函数换成 `exit_signal.compute_exit_score`。
落到 `backtest_data/results/exit_scores/YYYYMMDD.parquet`，每股一行。
"""
from __future__ import annotations

import sys
import time

import pandas as pd
from tqdm import tqdm

from .. import loaders
from ..data_warehouse.config import (
    BACKTEST_END_DATE,
    BACKTEST_START_DATE,
    WAREHOUSE_ROOT,
)
from ..data_warehouse.storage import exists, write_parquet
from .exit_signal import compute_exit_score
from .single_day import _forward_returns, _kline_stats, _vetos

DIR_EXIT_SCORES = WAREHOUSE_ROOT / "results" / "exit_scores"


def run_single_day(signal_date: str) -> pd.DataFrame:
    """对某信号日跑止盈打分 + T+N 收益。"""
    stock_list = loaders.load_stock_list()
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]
    sector_today = loaders.get_sector_flow_on(signal_date)

    rows = []
    for _, row in tqdm(
        stock_list.iterrows(),
        total=len(stock_list),
        desc=f"exit {signal_date}",
    ):
        symbol, name = row["symbol"], row["name"]
        # 60 日 kline 窗口（跟入场打分一致）
        kw = loaders.get_kline_window(symbol, signal_date, 60)
        stats = _kline_stats(kw)
        if not stats:
            continue

        # ✅ 加入一票否决过滤（跟入场回测一致）
        # 止盈信号应该只在"能持仓的股"上评估——ST/亏损/涨停/低价/低流动性 都不该持仓
        val_row = loaders.get_valuation_at(symbol, signal_date)
        val_dict = None if val_row is None else val_row.to_dict()
        veto = _vetos(symbol, name, stats, val_dict, signal_date)
        if veto is not None:
            continue

        exit_dict = compute_exit_score(symbol, signal_date, stats, sector_today)
        fr = _forward_returns(symbol, signal_date, [3, 5, 10])

        rows.append({
            "date": signal_date,
            "symbol": symbol,
            "name": name,
            **exit_dict,
            **fr,
        })

    return pd.DataFrame(rows)


def _out(date: str):
    return DIR_EXIT_SCORES / f"{date}.parquet"


def run(
    start_date: str = BACKTEST_START_DATE,
    end_date: str = BACKTEST_END_DATE,
) -> pd.DataFrame:
    cal = loaders.load_trade_cal()
    dates = [d for d in cal if start_date <= d <= end_date]
    print(f"止盈信号回测窗口 {start_date} - {end_date}，共 {len(dates)} 交易日")

    DIR_EXIT_SCORES.mkdir(parents=True, exist_ok=True)
    t_all = time.time()
    completed = []
    for d in dates:
        if exists(_out(d)):
            completed.append(d)
            continue
        t0 = time.time()
        df = run_single_day(d)
        write_parquet(df, _out(d))
        completed.append(d)
        elapsed = time.time() - t0
        remaining = len(dates) - len(completed)
        eta = remaining * elapsed / 60
        print(f"  [{d}] {len(df)} 行 {elapsed:.0f}s; 剩 {remaining} 天 ETA {eta:.0f} min")

    print(f"\n=== 总耗时 {(time.time() - t_all) / 60:.1f} min ===")

    frames = [pd.read_parquet(_out(d)) for d in completed]
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        run(sys.argv[1], sys.argv[2])
    else:
        run()
