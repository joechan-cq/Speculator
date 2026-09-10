"""报表公共工具：从 results/scores/*.parquet 加载全部 raw 数据。"""
from __future__ import annotations

import glob

import pandas as pd

from ..data_warehouse.config import DIR_RESULTS_SCORES

RETURN_COLS = ["r_3d", "r_5d", "r_10d"]
SIGNAL_COLS = [
    "s_sector", "s_main", "s_rel", "s_lhb", "s_block",
    "s_pullback", "s_val", "s_tov", "s_div",
    "s_macd", "s_ma", "s_brk",
    "s_kronos",
]


def load_all_scores() -> pd.DataFrame:
    """把 results/scores/ 下所有日期文件合并成一张大宽表。"""
    files = sorted(glob.glob(str(DIR_RESULTS_SCORES / "*.parquet")))
    if not files:
        raise FileNotFoundError(f"{DIR_RESULTS_SCORES} 下没有回测结果")
    frames = [pd.read_parquet(f) for f in files]
    return pd.concat(frames, ignore_index=True)


def scored_only(df: pd.DataFrame) -> pd.DataFrame:
    """过滤掉一票否决的记录，只留参与打分的行。"""
    return df[df["score"].notna()].copy()
