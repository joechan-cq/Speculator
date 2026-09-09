"""龙虎榜（tushare pro 源）。

两个接口：
- `top_list(trade_date)`：每日上榜股票列表（含净买入额、上榜原因）
- `top_inst(trade_date)`：每日营业部/机构席位明细（exalter 字段区分"机构专用"、沪深港通、营业部）

按日期分片落地：
- backtest_data/lhb_list/<YYYYMMDD>.parquet
- backtest_data/lhb_inst/<YYYYMMDD>.parquet

打分用途（8.1 龙虎榜机构档）：
- 强触发：机构专用席位近 5 日**连续 ≥ 2 日**净买入
- 弱触发：机构或沪深股通近 7 日出现在买入榜
- 反向：同一机构/游资次日出现在卖出席位（一日游炒作）

只保留主板 00/60。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_LHB_INST, DIR_LHB_LIST, DIR_META
from ..fetchers.fund_flow_tushare import _get_pro
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet


@rate_limited("tushare")
def _fetch_top_list(trade_date: str) -> pd.DataFrame:
    return _get_pro().top_list(trade_date=trade_date)


@rate_limited("tushare")
def _fetch_top_inst(trade_date: str) -> pd.DataFrame:
    return _get_pro().top_inst(trade_date=trade_date)


def _filter_main_board(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    df = df.copy()
    df["symbol"] = df["ts_code"].str[:6]
    return df[df["symbol"].str.startswith(("00", "60"))]


def _list_out(d: str) -> Path:
    return DIR_LHB_LIST / f"{d}.parquet"


def _inst_out(d: str) -> Path:
    return DIR_LHB_INST / f"{d}.parquet"


def _save_or_touch_empty(df: pd.DataFrame, path: Path) -> None:
    """写盘。空 DataFrame 也落一个空文件，避免下次重复请求。"""
    if df is None or df.empty:
        # 落一个只有列头的空 parquet
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=["_empty"]).to_parquet(
            path, engine="pyarrow", compression="snappy", index=False
        )
        return
    write_parquet(df, path)


def fetch_one_day(trade_date: str) -> tuple[bool, bool]:
    """抓单日两个接口，返回 (list_ok, inst_ok)。"""
    list_ok = inst_ok = True
    lp, ip = _list_out(trade_date), _inst_out(trade_date)

    if not exists(lp):
        try:
            df = _fetch_top_list(trade_date)
            _save_or_touch_empty(_filter_main_board(df), lp)
        except Exception as e:
            logger.error(f"[lhb_list] {trade_date} 失败：{e}")
            list_ok = False
    if not exists(ip):
        try:
            df = _fetch_top_inst(trade_date)
            _save_or_touch_empty(_filter_main_board(df), ip)
        except Exception as e:
            logger.error(f"[lhb_inst] {trade_date} 失败：{e}")
            inst_ok = False
    return list_ok, inst_ok


def fetch_and_save() -> dict:
    cal = read_parquet(DIR_META / "trade_cal.parquet")
    dates = cal["trade_date"].tolist()
    logger.info(f"[lhb] 开始批量抓取，共 {len(dates)} 个交易日 × 2 接口")

    success, failed = 0, 0
    fail_dates: list[str] = []
    for d in tqdm(dates, desc="lhb"):
        l_ok, i_ok = fetch_one_day(d)
        if l_ok and i_ok:
            success += 1
        else:
            failed += 1
            fail_dates.append(d)

    logger.info(f"[lhb] 完成：success={success}, failed={failed}")
    if fail_dates:
        (DIR_LHB_LIST / "_failed.txt").write_text("\n".join(fail_dates), encoding="utf-8")
    return {"success": success, "failed": failed}
