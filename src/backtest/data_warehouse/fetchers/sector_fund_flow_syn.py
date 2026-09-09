"""合成板块资金流（基于已抓 fund_flow_tushare + 行业映射 aggregate）。

不发起任何网络调用，纯本地聚合：
1. 读所有 fund_flow_tushare/YYYYMMDD.parquet（个股主力净额，单位万元）
2. 读 meta/stock_industry.parquet（股票→行业映射）
3. 按 (trade_date, industry) sum 主力净额，同日按 net_inflow 降序排名

产出单文件 backtest_data/sector_fund_flow_syn/all.parquet，字段：
- trade_date (YYYYMMDD)
- industry
- net_inflow_yuan（主力净流入，单位**元**——从万元换算）
- num_stocks（该日该行业参与统计的股票数）
- rank_desc（按 net_inflow 降序在当日板块中的排名，1 表示流入最多）

单位换算注意：tushare moneyflow 是万元，这里统一换算成元，方便下游对齐策略里
"1亿元" (>1e8) 这类阈值判断。
"""
from __future__ import annotations

import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_FUND_FLOW_TUSHARE, DIR_META, DIR_SECTOR_FUND_FLOW_SYN
from ..storage import read_parquet, write_parquet


def fetch_and_save() -> pd.DataFrame:
    industry_map = read_parquet(DIR_META / "stock_industry.parquet")[
        ["symbol", "industry"]
    ]
    industry_map = industry_map[industry_map["industry"].notna()]
    logger.info(f"[sector_syn] 行业映射：{len(industry_map)} 只，{industry_map['industry'].nunique()} 个行业")

    ff_files = sorted(DIR_FUND_FLOW_TUSHARE.glob("*.parquet"))
    logger.info(f"[sector_syn] 待聚合日期文件：{len(ff_files)}")

    all_daily = []
    for f in tqdm(ff_files, desc="sector_syn"):
        day = read_parquet(f)[["trade_date", "symbol", "main_net_amount"]]
        merged = day.merge(industry_map, on="symbol", how="inner")
        if merged.empty:
            continue
        # 聚合（万元 → 元）
        agg = (
            merged.groupby(["trade_date", "industry"], as_index=False)
            .agg(net_inflow_yuan=("main_net_amount", lambda s: float(s.sum() * 1e4)),
                 num_stocks=("symbol", "count"))
        )
        # 按当日行业净流入降序排名
        agg = agg.assign(
            rank_desc=agg["net_inflow_yuan"]
            .rank(method="min", ascending=False)
            .astype(int)
        )
        all_daily.append(agg)

    result = pd.concat(all_daily, ignore_index=True)
    out = DIR_SECTOR_FUND_FLOW_SYN / "all.parquet"
    write_parquet(result, out)
    logger.info(
        f"[sector_syn] 已写入 {out}，共 {len(result)} 行 "
        f"({result['trade_date'].nunique()} 天 × {result['industry'].nunique()} 行业)"
    )
    return result
