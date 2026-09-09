"""parquet 读写工具。

统一封装 pandas.to_parquet / read_parquet，避免各处散落引擎参数；
提供"已存在 → 跳过"和"分片按 key 落盘"两种最常用模式。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    """写单个 parquet 文件（父目录不存在自动创建）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, engine="pyarrow", compression="snappy", index=False)


def read_parquet(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path, engine="pyarrow")


def exists(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0
