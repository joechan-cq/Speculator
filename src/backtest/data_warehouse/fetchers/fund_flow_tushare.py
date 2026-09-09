"""个股主力资金流批量抓取（tushare pro 源）。

背景：东财 `stock_individual_fund_flow` 反爬严格无法批量。改用 tushare pro
的 `moneyflow` 接口——按 trade_date 批量拉全市场（一次 ~5000 只，1s 内返回），
122 个交易日只需 ~10 分钟就能全部搞完。

Token 从 `.env` 的 `TUSHARE_TOKEN` 读取；`.env` 已在 gitignore。

落地按日期分片：backtest_data/fund_flow_tushare/<YYYYMMDD>.parquet

打分阶段用的字段（从 tushare 原字段推导）：
- main_net_amount = (buy_lg_amount + buy_elg_amount) - (sell_lg_amount + sell_elg_amount)
- super_large_net_amount = buy_elg_amount - sell_elg_amount
- large_net_amount = buy_lg_amount - sell_lg_amount
（单位：**万元**，与东财版的"元"不同，打分脚本需注意换算）

只保留主板 00 + 60 前缀，其他板块过滤掉。
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import tushare as ts
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_FUND_FLOW_TUSHARE, DIR_META
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet


def _load_token() -> str:
    """从 .env 或环境变量读 TUSHARE_TOKEN。"""
    token = os.getenv("TUSHARE_TOKEN")
    if token:
        return token
    env_path = Path(__file__).resolve().parents[4] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("TUSHARE_TOKEN="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("TUSHARE_TOKEN 未设置（检查 .env 或环境变量）")


_pro = None


def _get_pro():
    global _pro
    if _pro is None:
        ts.set_token(_load_token())
        _pro = ts.pro_api()
    return _pro


@rate_limited("tushare")
def _fetch_one_date(trade_date: str) -> pd.DataFrame:
    """拉单日全市场资金流。"""
    return _get_pro().moneyflow(trade_date=trade_date)


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """tushare 原始 df → 项目字段。只保留主板 00/60。"""
    df = raw.copy()
    # 只保留主板
    df = df[df["ts_code"].str.startswith(("00", "60"))]
    # 拆 symbol / market
    df["symbol"] = df["ts_code"].str[:6]
    df["market"] = df["ts_code"].str[7:].str.lower()  # SH/SZ → sh/sz

    # 派生字段（单位：万元）
    df["main_net_amount"] = (
        (df["buy_lg_amount"] + df["buy_elg_amount"])
        - (df["sell_lg_amount"] + df["sell_elg_amount"])
    )
    df["super_large_net_amount"] = df["buy_elg_amount"] - df["sell_elg_amount"]
    df["large_net_amount"] = df["buy_lg_amount"] - df["sell_lg_amount"]
    df["medium_net_amount"] = df["buy_md_amount"] - df["sell_md_amount"]
    df["small_net_amount"] = df["buy_sm_amount"] - df["sell_sm_amount"]

    cols = [
        "trade_date", "symbol", "market",
        "main_net_amount", "super_large_net_amount", "large_net_amount",
        "medium_net_amount", "small_net_amount",
        "net_mf_amount",  # tushare 自带的净额，也保留
    ]
    return df[cols]


def _out_path(trade_date: str) -> Path:
    return DIR_FUND_FLOW_TUSHARE / f"{trade_date}.parquet"


def fetch_one_and_save(trade_date: str) -> bool:
    path = _out_path(trade_date)
    if exists(path):
        return True
    try:
        raw = _fetch_one_date(trade_date)
        if raw is None or raw.empty:
            logger.debug(f"[fund_flow_ts] {trade_date} 返回空，跳过")
            return False
        df = _normalize(raw)
        write_parquet(df, path)
        return True
    except Exception as e:
        logger.error(f"[fund_flow_ts] {trade_date} 抓取失败：{e}")
        return False


def fetch_and_save() -> dict:
    """按 trade_cal 遍历所有交易日拉 moneyflow。"""
    cal = read_parquet(DIR_META / "trade_cal.parquet")
    dates = cal["trade_date"].tolist()
    logger.info(f"[fund_flow_ts] 开始批量抓取，共 {len(dates)} 个交易日（tushare pro）")

    success, failed, skipped = 0, 0, 0
    fail_dates: list[str] = []

    for d in tqdm(dates, desc="fund_flow_ts"):
        if exists(_out_path(d)):
            skipped += 1
            continue
        ok = fetch_one_and_save(d)
        if ok:
            success += 1
        else:
            failed += 1
            fail_dates.append(d)

    logger.info(
        f"[fund_flow_ts] 完成：new={success}, skipped={skipped}, failed={failed}"
    )
    if fail_dates:
        fail_path = DIR_FUND_FLOW_TUSHARE / "_failed.txt"
        fail_path.write_text("\n".join(fail_dates), encoding="utf-8")
        logger.warning(f"[fund_flow_ts] 失败列表已写入 {fail_path}")
    return {"success": success, "skipped": skipped, "failed": failed}
