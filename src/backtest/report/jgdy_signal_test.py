"""机构调研密集信号回测（1 次 API 调用）。

- 调用 stock_jgdy_detail_em(date=起始日) 拉近几个月调研明细
- 按 (调研日期, 代码) 聚合 → count(distinct 调研机构) 得每日"机构关注度"
- 各 top N 组合的 T+3/5/10 前向收益 vs 全市场基准

**东财 API 反爬敏感——本脚本全程只调 1 次。**
"""
from __future__ import annotations

import sys
import time

import akshare as ak
import pandas as pd

from .. import loaders
from ..data_warehouse.config import DIR_RESULTS_REPORT

START_DATE = "20260907"   # 调研数据起始（近 1 周，减少分页量）
FORWARD_DAYS = [3, 5, 10]
TOP_LIST = [3, 5, 10]


def fetch_once() -> pd.DataFrame:
    print(f"[fetch] 调用 stock_jgdy_detail_em(date={START_DATE})...")
    t0 = time.time()
    df = ak.stock_jgdy_detail_em(date=START_DATE)
    print(f"[fetch] 返回 {len(df)} 行，{time.time() - t0:.1f}s")
    return df


def _forward_return(symbol: str, buy_date: str, n_days: int) -> float | None:
    kline = loaders.load_kline(symbol)
    if kline.empty:
        return None
    date_col = "date" if "date" in kline.columns else "trade_date"
    kmap = kline.set_index(date_col)
    dates = list(kmap.index)
    if buy_date not in dates:
        return None
    i = dates.index(buy_date)
    if i + n_days >= len(dates):
        return None
    buy = kmap.iloc[i + 1]["open"] if i + 1 < len(dates) else None
    sell = kmap.iloc[i + 1 + n_days]["close"] if i + 1 + n_days < len(dates) else None
    if buy is None or sell is None or buy <= 0:
        return None
    return (sell - buy) / buy * 100


def analyze(raw: pd.DataFrame) -> str:
    # 只留主板
    raw["代码"] = raw["代码"].astype(str).str.zfill(6)
    raw = raw[raw["代码"].str.startswith(("00", "60"))].copy()
    raw["调研日期"] = pd.to_datetime(raw["调研日期"]).dt.strftime("%Y%m%d")

    # 每日聚合：每股当日机构数
    agg = raw.groupby(["调研日期", "代码"]).agg(
        n_institutions=("调研机构", "nunique"),
        name=("名称", "first"),
    ).reset_index()
    print(f"[agg] {len(agg)} 条 (股, 日) 组合，横跨 {agg['调研日期'].nunique()} 日")

    # 每日 top N
    all_rows = []
    for buy_date, g in agg.groupby("调研日期"):
        g = g.sort_values("n_institutions", ascending=False).reset_index(drop=True)
        for top_n in TOP_LIST:
            top = g.head(top_n)
            for _, r in top.iterrows():
                all_rows.append({
                    "buy_date": buy_date,
                    "symbol": r["代码"],
                    "top_bucket": f"top{top_n}",
                    "n_inst": r["n_institutions"],
                })
    picks = pd.DataFrame(all_rows)

    # 前向收益（T+1 open 买 → T+1+N close 卖）
    print(f"[fwd] 计算 {len(picks)} 条前向收益...")
    for n in FORWARD_DAYS:
        picks[f"r_{n}d"] = picks.apply(
            lambda r: _forward_return(r["symbol"], r["buy_date"], n),
            axis=1,
        )

    # 基准：所有主板股在同一天的均值收益
    print("[base] 构建全市场基准...")
    stock_list = loaders.load_stock_list()
    main = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]["symbol"].tolist()
    dates = sorted(agg["调研日期"].unique())
    base_rows = []
    for i, sym in enumerate(main):
        if i % 500 == 0:
            print(f"  base {i}/{len(main)}")
        kline = loaders.load_kline(sym)
        if kline.empty:
            continue
        date_col = "date" if "date" in kline.columns else "trade_date"
        kmap = kline.set_index(date_col)
        klist = list(kmap.index)
        for d in dates:
            if d not in kmap.index:
                continue
            idx = klist.index(d)
            if idx + 1 >= len(klist):
                continue
            buy = kmap.iloc[idx + 1]["open"]
            if buy <= 0:
                continue
            row = {"buy_date": d, "symbol": sym}
            for n in FORWARD_DAYS:
                if idx + 1 + n < len(klist):
                    sell = kmap.iloc[idx + 1 + n]["close"]
                    row[f"r_{n}d"] = (sell - buy) / buy * 100
                else:
                    row[f"r_{n}d"] = None
            base_rows.append(row)
    base = pd.DataFrame(base_rows)
    print(f"[base] {len(base)} 条")

    # 报告
    lines = [
        "# 机构调研密集信号回测",
        "",
        f"> API 调用：`stock_jgdy_detail_em(date={START_DATE})` 一次",
        f"> 调研明细原始：{len(raw)} 行主板；聚合到 (股, 日) {len(agg)} 条",
        f"> 覆盖交易日数：{agg['调研日期'].nunique()}",
        f"> 前向收益口径：T+1 open 买 → T+1+N close 卖",
        "",
        "## 一、Top N 命中率 vs 全市场基准",
        "",
        "| Bucket | 样本 | T+3 均值 | T+5 均值 | T+10 均值 | T+5 胜率 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for bucket in ["top3", "top5", "top10"]:
        sub = picks[picks["top_bucket"] == bucket]
        r3 = sub["r_3d"].mean()
        r5 = sub["r_5d"].mean()
        r10 = sub["r_10d"].mean()
        win5 = (sub["r_5d"] > 0).mean() * 100
        lines.append(f"| {bucket} | {len(sub)} | {r3:+.3f}% | {r5:+.3f}% | {r10:+.3f}% | {win5:.1f}% |")
    # baseline
    b3, b5, b10 = base["r_3d"].mean(), base["r_5d"].mean(), base["r_10d"].mean()
    bwin5 = (base["r_5d"] > 0).mean() * 100
    lines.append(f"| **全市场基准** | {len(base)} | {b3:+.3f}% | {b5:+.3f}% | {b10:+.3f}% | {bwin5:.1f}% |")

    lines += [
        "",
        "## 二、超额收益（top - baseline）",
        "",
        "| Bucket | Δ T+3 | Δ T+5 | Δ T+10 |",
        "|---|---:|---:|---:|",
    ]
    for bucket in ["top3", "top5", "top10"]:
        sub = picks[picks["top_bucket"] == bucket]
        lines.append(
            f"| {bucket} | {sub['r_3d'].mean() - b3:+.3f}% "
            f"| {sub['r_5d'].mean() - b5:+.3f}% "
            f"| {sub['r_10d'].mean() - b10:+.3f}% |"
        )

    lines += [
        "",
        "## 三、按机构数分桶（top10 内进一步分档）",
        "",
    ]
    top10 = picks[picks["top_bucket"] == "top10"].copy()
    top10["inst_bucket"] = pd.cut(
        top10["n_inst"],
        bins=[0, 3, 10, 30, 999],
        labels=["1-3家", "4-10家", "11-30家", ">30家"],
    )
    bucket_stats = top10.groupby("inst_bucket", observed=True).agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
    ).round(3)
    lines.append(bucket_stats.reset_index().to_markdown(index=False))

    return "\n".join(lines)


def main() -> None:
    raw = fetch_once()
    md = analyze(raw)
    out = DIR_RESULTS_REPORT / "jgdy_signal_test.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告落地：{out}\n")
    print(md)


if __name__ == "__main__":
    main()
