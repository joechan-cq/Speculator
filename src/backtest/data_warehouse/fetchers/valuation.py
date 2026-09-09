"""估值指标（tushare daily_basic）。

单日拉全市场 5000+ 行，含字段：
- pe（静态市盈率）、pe_ttm（滚动市盈率，策略推荐）
- pb、ps、ps_ttm、dv_ratio、dv_ttm
- turnover_rate（换手率）、turnover_rate_f、volume_ratio
- total_share / float_share / free_share
- total_mv（总市值，万元）、circ_mv（流通市值，万元）

用途：
- 8.1 估值分位打分：需要 3 年历史 PE
- 8.1 小盘股一票否决：total_mv < 50 亿元
- 顺带补齐 stock_list 缺市值字段

抓取窗口：20230415 - 20260908（覆盖 3 年 PE 分位所需）
落地：backtest_data/valuation/<YYYYMMDD>.parquet

只保留主板 00/60。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_VALUATION, VALUATION_FETCH_END, VALUATION_FETCH_START
from ..fetchers.fund_flow_tushare import _get_pro
from ..rate_limiter import rate_limited
from ..storage import exists, write_parquet


@rate_limited("tushare")
def _fetch_one_date(trade_date: str) -> pd.DataFrame:
    return _get_pro().daily_basic(trade_date=trade_date)


@rate_limited("tushare")
def _fetch_trade_cal(start: str, end: str) -> pd.DataFrame:
    return _get_pro().trade_cal(start_date=start, end_date=end, is_open="1")


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["symbol"] = df["ts_code"].str[:6]
    df["market"] = df["ts_code"].str[7:].str.lower()
    df = df[df["symbol"].str.startswith(("00", "60"))]
    return df


def _out(d: str) -> Path:
    return DIR_VALUATION / f"{d}.parquet"


def _save_or_touch_empty(df: pd.DataFrame, path: Path) -> None:
    if df is None or df.empty:
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=["_empty"]).to_parquet(
            path, engine="pyarrow", compression="snappy", index=False
        )
        return
    write_parquet(df, path)


def fetch_and_save() -> dict:
    logger.info(
        f"[valuation] 抓取窗口 {VALUATION_FETCH_START} - {VALUATION_FETCH_END}（3 年 PE 分位所需）"
    )
    cal = _fetch_trade_cal(VALUATION_FETCH_START, VALUATION_FETCH_END)
    dates = sorted(cal["cal_date"].tolist())
    logger.info(f"[valuation] 交易日 {len(dates)} 个")

    success, failed, skipped = 0, 0, 0
    fail_dates: list[str] = []

    for d in tqdm(dates, desc="valuation"):
        if exists(_out(d)):
            skipped += 1
            continue
        try:
            raw = _fetch_one_date(d)
            _save_or_touch_empty(_normalize(raw), _out(d))
            success += 1
        except Exception as e:
            logger.error(f"[valuation] {d} 失败：{e}")
            failed += 1
            fail_dates.append(d)

    logger.info(
        f"[valuation] 完成：new={success}, skipped={skipped}, failed={failed}"
    )
    if fail_dates:
        (DIR_VALUATION / "_failed.txt").write_text("\n".join(fail_dates), encoding="utf-8")
    return {"success": success, "skipped": skipped, "failed": failed}
