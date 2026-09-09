"""全窗口批量回测。

对信号窗口 [BACKTEST_START_DATE, BACKTEST_END_DATE] 内所有交易日，逐日调用
`single_day.run_single_day` 打分并写盘。支持中断续跑：已有 parquet 的日期跳过。

使用：
    python -m src.backtest.scorer.full_window
    python -m src.backtest.scorer.full_window 20260601 20260630   # 指定子窗口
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
    DIR_RESULTS_REPORT,
    DIR_RESULTS_SCORES,
)
from ..data_warehouse.storage import exists, write_parquet
from .single_day import run_single_day


def _out(date: str):
    return DIR_RESULTS_SCORES / f"{date}.parquet"


def run(start_date: str = BACKTEST_START_DATE, end_date: str = BACKTEST_END_DATE) -> pd.DataFrame:
    cal = loaders.load_trade_cal()
    dates = [d for d in cal if start_date <= d <= end_date]
    print(f"回测窗口 {start_date} - {end_date}，共 {len(dates)} 个交易日")

    t_all = time.time()
    completed_dates = []
    for d in tqdm(dates, desc="full_window"):
        if exists(_out(d)):
            completed_dates.append(d)
            continue
        t0 = time.time()
        df = run_single_day(d)
        write_parquet(df, _out(d))
        completed_dates.append(d)
        elapsed = time.time() - t0
        remaining = len(dates) - len(completed_dates)
        eta_min = remaining * elapsed / 60
        print(f"  [{d}] {len(df)} 行，{elapsed:.0f}s；剩余 {remaining} 天，ETA ~{eta_min:.0f} min")

    print(f"\n=== 总耗时 {(time.time() - t_all) / 60:.1f} min ===")
    print(f"合并结果...")

    frames = [pd.read_parquet(_out(d)) for d in completed_dates]
    full = pd.concat(frames, ignore_index=True)
    print(f"总记录：{len(full)}")
    return full


def _build_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """分数-收益矩阵（按 score 分组）。"""
    scored = df[df["score"].notna()]
    return scored.groupby("score").agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
        r_3d_win=("r_3d", lambda s: (s > 0).mean() * 100),
        r_5d_win=("r_5d", lambda s: (s > 0).mean() * 100),
        r_10d_win=("r_10d", lambda s: (s > 0).mean() * 100),
    ).round(2)


def _build_veto_counts(df: pd.DataFrame) -> pd.DataFrame:
    """一票否决原因分布。"""
    vc = df["veto"].value_counts().reset_index()
    vc.columns = ["veto_reason", "count"]
    return vc


def _build_threshold_summary(df: pd.DataFrame, threshold: int = 3) -> pd.DataFrame:
    """阈值分组对比（≥threshold vs <threshold）。"""
    scored = df[df["score"].notna()]
    hi = scored[scored["score"] >= threshold]
    lo = scored[scored["score"] < threshold]
    rows = []
    for label, group in [(f">={threshold}", hi), (f"<{threshold}", lo)]:
        rows.append({
            "group": label, "n": len(group),
            "r_3d": round(group["r_3d"].mean(), 3),
            "r_5d": round(group["r_5d"].mean(), 3),
            "r_10d": round(group["r_10d"].mean(), 3),
        })
    return pd.DataFrame(rows)


def _save_report(df: pd.DataFrame) -> None:
    """把矩阵/否决/阈值对比写到 backtest_data/results/report/ 下。"""
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)

    matrix = _build_matrix(df)
    veto = _build_veto_counts(df)
    thresh = _build_threshold_summary(df, threshold=3)

    # parquet（供后续脚本 join / 二次分析）
    matrix.reset_index().to_parquet(DIR_RESULTS_REPORT / "matrix.parquet")
    veto.to_parquet(DIR_RESULTS_REPORT / "veto_counts.parquet")
    thresh.to_parquet(DIR_RESULTS_REPORT / "threshold_summary.parquet")

    # markdown（人可读版）
    md_path = DIR_RESULTS_REPORT / "matrix.md"
    scored = df[df["score"].notna()]
    date_range = f"{df['date'].min()} - {df['date'].max()}"
    md_lines = [
        f"# 分数-收益矩阵",
        f"",
        f"- 回测窗口：{date_range}",
        f"- 交易日数：{df['date'].nunique()}",
        f"- 总样本：{len(df)}",
        f"- 一票否决：{df['veto'].notna().sum()}",
        f"- 参与打分：{len(scored)}",
        f"",
        f"## 分数-收益矩阵",
        f"",
        matrix.reset_index().to_markdown(index=False),
        f"",
        f"## 阈值分组对比（≥3 vs <3）",
        f"",
        thresh.to_markdown(index=False),
        f"",
        f"## 一票否决拆分",
        f"",
        veto.to_markdown(index=False),
    ]
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"\n报表已落地：\n  {DIR_RESULTS_REPORT}/matrix.parquet\n  {DIR_RESULTS_REPORT}/matrix.md")


def _print_report(df: pd.DataFrame) -> None:
    print(f"\n=== 一票否决拆分（全窗口）===")
    print(df["veto"].value_counts().head(10))

    scored = df[df["score"].notna()]
    print(f"\n=== 分数分布（全窗口）===")
    print(scored["score"].value_counts().sort_index())

    print(f"\n=== 分数-收益矩阵（全窗口）===")
    print(_build_matrix(df))

    print(f"\n=== 阈值分组对比（≥3 分 vs <3 分）===")
    print(_build_threshold_summary(df, threshold=3))

    _save_report(df)


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        start, end = sys.argv[1], sys.argv[2]
    else:
        start, end = BACKTEST_START_DATE, BACKTEST_END_DATE
    df = run(start, end)
    _print_report(df)
