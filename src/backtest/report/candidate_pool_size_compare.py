"""候选池数量对比回测：15+5 (v9 现状) vs 20+10 (新配置)。

复用 candidate_pool_analysis 的核心构建逻辑，参数化 (inst_n, rep_n)，
对每种配置输出：覆盖率、池内收益、池 + score≥3 组合收益、胜率。
"""
from __future__ import annotations

from datetime import datetime, timedelta

import akshare as ak
import pandas as pd

from ..data_warehouse.config import DIR_LHB_INST, DIR_RESULTS_REPORT
from .common import load_all_scores, scored_only

LOOKBACK_DAYS = 10
CONFIGS = [
    ("v9 现状 (15+5)", 15, 5),
    ("新方案 (20+10)", 20, 10),
]


def _load_lhb_inst_all() -> pd.DataFrame:
    frames = []
    for f in sorted(DIR_LHB_INST.glob("*.parquet")):
        df = pd.read_parquet(f)
        if "_empty" in df.columns:
            continue
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    out["trade_date"] = out["trade_date"].astype(str)
    out["symbol"] = out["symbol"].astype(str)
    return out


def _inst_pool(dates: list[str], lhb_all: pd.DataFrame, n: int) -> dict[str, set[str]]:
    pool: dict[str, set[str]] = {}
    for date in dates:
        end_d = datetime.strptime(date, "%Y%m%d")
        start_s = (end_d - timedelta(days=LOOKBACK_DAYS)).strftime("%Y%m%d")
        sub = lhb_all[(lhb_all["trade_date"] >= start_s) & (lhb_all["trade_date"] <= date)]
        sub = sub[sub["net_buy"] > 0]
        if sub.empty:
            pool[date] = set()
            continue
        agg = sub.groupby("symbol", as_index=False)["net_buy"].sum()
        top = agg.sort_values("net_buy", ascending=False).head(n)
        pool[date] = set(top["symbol"].astype(str))
    return pool


def _repurchase_pool(n: int) -> set[str]:
    try:
        df = ak.stock_repurchase_em()
        if df is None or df.empty:
            return set()
        symbol_col = next((c for c in df.columns if c in ("股票代码", "代码")), None)
        progress_col = next((c for c in df.columns if "进度" in c), None)
        amount_col = next((c for c in df.columns if "已回购金额" in c), None)
        if not (symbol_col and progress_col and amount_col):
            return set()
        df = df[df[progress_col].astype(str).str.contains("实施中|完成", na=False)].copy()
        df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)
        df = df[df[amount_col] > 0]
        df["_sym"] = df[symbol_col].astype(str).str.zfill(6)
        df = df[df["_sym"].str.startswith(("00", "60"))]
        top = df.sort_values(amount_col, ascending=False).head(n)
        return set(top["_sym"].tolist())
    except Exception as e:
        print(f"[warn] 回购拉取失败：{e}")
        return set()


def _stats(sub: pd.DataFrame) -> dict:
    def _one(col):
        return {
            "n": len(sub),
            "mean": sub[col].mean() if len(sub) else None,
            "win": (sub[col] > 0).mean() * 100 if len(sub) else None,
        }
    return {"r_3d": _one("r_3d"), "r_5d": _one("r_5d"), "r_10d": _one("r_10d")}


def analyze() -> str:
    df = scored_only(load_all_scores())
    print(f"[data] {len(df)} 打分记录 × {df['date'].nunique()} 日")

    lhb_all = _load_lhb_inst_all()
    if lhb_all.empty:
        return "❌ 无龙虎榜历史数据"

    dates = sorted(df["date"].unique())
    baseline_r5 = df["r_5d"].mean()
    baseline_win5 = (df["r_5d"] > 0).mean() * 100

    lines = [
        "# 候选池数量对比：15+5 vs 20+10",
        "",
        f"> 回测窗口：{df['date'].min()} ~ {df['date'].max()}（{df['date'].nunique()} 交易日）",
        f"> 全市场基准 T+5：{baseline_r5:+.3f}% / 胜率 {baseline_win5:.1f}%",
        "",
        "## 一、覆盖率对比",
        "",
        "| 配置 | 每日平均池大小 | 池内样本 | 覆盖率 |",
        "|---|---:|---:|---:|",
    ]

    all_results = {}
    for name, inst_n, rep_n in CONFIGS:
        inst_pool = _inst_pool(dates, lhb_all, inst_n)
        rep_pool = _repurchase_pool(rep_n)
        pool_by_date = {d: inst_pool.get(d, set()) | rep_pool for d in dates}
        coverage = [len(pool_by_date[d]) for d in dates]
        avg_pool_size = sum(coverage) / len(coverage)

        df_c = df.copy()
        df_c["in_pool"] = df_c.apply(lambda r: r["symbol"] in pool_by_date.get(r["date"], set()), axis=1)
        in_pool_n = int(df_c["in_pool"].sum())
        coverage_pct = df_c["in_pool"].mean() * 100

        lines.append(
            f"| {name} | {avg_pool_size:.1f} | {in_pool_n} | {coverage_pct:.2f}% |"
        )
        all_results[name] = (df_c, avg_pool_size)

    # 池本身 T+3/5/10 表现
    lines += [
        "",
        "## 二、候选池本身表现（未过分数）",
        "",
        "| 配置 | 样本 | T+3 | T+5 | T+10 | T+5 胜率 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, _, _ in CONFIGS:
        df_c, _ = all_results[name]
        pool_sub = df_c[df_c["in_pool"]]
        s = _stats(pool_sub)
        lines.append(
            f"| {name} | {s['r_3d']['n']} "
            f"| {s['r_3d']['mean']:+.3f}% "
            f"| {s['r_5d']['mean']:+.3f}% "
            f"| {s['r_10d']['mean']:+.3f}% "
            f"| {s['r_5d']['win']:.1f}% |"
        )
    lines.append(
        f"| **全市场基准** | {len(df)} "
        f"| {df['r_3d'].mean():+.3f}% | {baseline_r5:+.3f}% | {df['r_10d'].mean():+.3f}% "
        f"| {baseline_win5:.1f}% |"
    )

    # 池 + score ≥ 3（实盘阈值）
    lines += [
        "",
        "## 三、候选池 + 打分 ≥ 3（实盘阈值）",
        "",
        "| 配置 | 样本 | 每日平均入场 | T+3 | T+5 | T+10 | T+5 胜率 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    n_days = df["date"].nunique()
    for name, _, _ in CONFIGS:
        df_c, _ = all_results[name]
        sub = df_c[df_c["in_pool"] & (df_c["score"] >= 3)]
        if sub.empty:
            continue
        s = _stats(sub)
        lines.append(
            f"| {name} | {len(sub)} | {len(sub)/n_days:.2f} "
            f"| {s['r_3d']['mean']:+.3f}% "
            f"| {s['r_5d']['mean']:+.3f}% "
            f"| {s['r_10d']['mean']:+.3f}% "
            f"| {s['r_5d']['win']:.1f}% |"
        )

    # score ≥ 4 也看一下
    lines += [
        "",
        "## 四、候选池 + 打分 ≥ 4",
        "",
        "| 配置 | 样本 | 每日平均入场 | T+3 | T+5 | T+10 | T+5 胜率 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, _, _ in CONFIGS:
        df_c, _ = all_results[name]
        sub = df_c[df_c["in_pool"] & (df_c["score"] >= 4)]
        if sub.empty:
            lines.append(f"| {name} | 0 | 0 | - | - | - | - |")
            continue
        s = _stats(sub)
        lines.append(
            f"| {name} | {len(sub)} | {len(sub)/n_days:.2f} "
            f"| {s['r_3d']['mean']:+.3f}% "
            f"| {s['r_5d']['mean']:+.3f}% "
            f"| {s['r_10d']['mean']:+.3f}% "
            f"| {s['r_5d']['win']:.1f}% |"
        )

    lines += [
        "",
        "## 五、关键判读",
        "",
        "- 池扩大后**样本量增加**：LLM 有更多标的可挑",
        "- 关注：**T+5 均值和胜率是否随池扩大而稀释**（说明新增标的质量不如原池）",
        "- 若扩大后 ≥3 分组表现变差 → 说明池扩大稀释了 alpha；反之则值得扩",
    ]

    return "\n".join(lines)


def main() -> None:
    md = analyze()
    out = DIR_RESULTS_REPORT / "candidate_pool_size_compare.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告落地：{out}\n")
    print(md)


if __name__ == "__main__":
    main()
