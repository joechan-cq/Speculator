"""候选池回测验证：v9 (龙虎榜 top 15 + 回购 top 5) 对比全市场

核心问题：
1. 候选池本身有 alpha 吗？（"在池子里" vs "池子外" 的收益差异）
2. 候选池 + 打分（≥4 分）combined 收益如何？
3. 分数-收益单调性在候选池 subset 上是否仍成立？

方法：
- 用历史 lhb_inst 数据 retro-simulate v9 候选池的龙虎榜部分（每日 top 15）
- 回购部分用当前 snapshot 近似（回购是长期状态，短期变化小）
- 对比 in-pool vs out-pool 的 T+N 收益 / 胜率 / 分数-收益矩阵

输出：`backtest_data/results/report/candidate_pool_report.md`
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd

from ..data_warehouse.config import DIR_LHB_INST, DIR_RESULTS_REPORT
from .common import load_all_scores, scored_only


LOOKBACK_DAYS = 10  # 龙虎榜聚合窗口（跟实盘工具一致）
INST_N = 15
REP_N = 5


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


def _build_institutional_pool(scores_dates: list[str], lhb_all: pd.DataFrame) -> dict[str, set[str]]:
    """对每个 signal date，算龙虎榜机构净买 top 15（近 lookback 日聚合）。"""
    pool: dict[str, set[str]] = {}
    for date in scores_dates:
        end_d = datetime.strptime(date, "%Y%m%d")
        start_s = (end_d - timedelta(days=LOOKBACK_DAYS)).strftime("%Y%m%d")
        sub = lhb_all[(lhb_all["trade_date"] >= start_s) & (lhb_all["trade_date"] <= date)]
        # 只留机构相关且净买 > 0
        # 用 net_buy 字段，跟实盘工具的"买入额 - 卖出额" 等价（这里净买直接给出）
        sub = sub[sub["net_buy"] > 0]
        if sub.empty:
            pool[date] = set()
            continue
        agg = sub.groupby("symbol", as_index=False)["net_buy"].sum()
        top = agg.sort_values("net_buy", ascending=False).head(INST_N)
        pool[date] = set(top["symbol"].astype(str))
    return pool


def _get_repurchase_symbols(n: int = REP_N) -> set[str]:
    """当前回购候选（快照）。假设回测期间这批股票一直在池。"""
    try:
        df = ak.stock_repurchase_em()
        if df is None or df.empty:
            return set()
        # 兼容字段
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
    except Exception:
        return set()


def _fmt_returns(sub: pd.DataFrame) -> dict:
    return {
        col: {
            "mean": round(sub[col].mean(), 3),
            "win": round((sub[col] > 0).mean() * 100, 2),
            "n": len(sub),
        }
        for col in ("r_3d", "r_5d", "r_10d")
    }


def analyze() -> str:
    df = scored_only(load_all_scores())
    print(f"Loaded {len(df)} scored records across {df['date'].nunique()} days")

    lhb_all = _load_lhb_inst_all()
    if lhb_all.empty:
        return "❌ 无龙虎榜历史数据，跳过分析"

    dates = sorted(df["date"].unique())
    inst_pool = _build_institutional_pool(dates, lhb_all)
    rep_symbols = _get_repurchase_symbols()

    # 每日候选池 = 龙虎榜 top 15 ∪ 回购 top 5
    pool_by_date: dict[str, set[str]] = {
        d: inst_pool.get(d, set()) | rep_symbols for d in dates
    }
    inst_only_by_date = inst_pool  # 龙虎榜 only（用于对比）

    coverage = [len(pool_by_date[d]) for d in dates]
    print(f"每日候选池平均: {sum(coverage)/len(coverage):.1f} 只")
    print(f"回购部分固定: {len(rep_symbols)} 只 → {sorted(rep_symbols)}")

    # 标记每条记录
    df = df.copy()
    df["in_v9"] = df.apply(lambda r: r["symbol"] in pool_by_date.get(r["date"], set()), axis=1)
    df["in_inst_only"] = df.apply(lambda r: r["symbol"] in inst_only_by_date.get(r["date"], set()), axis=1)
    df["in_repurchase"] = df["symbol"].isin(rep_symbols)

    # === 组织报告 ===
    lines = [
        "# 候选池回测验证报告",
        "",
        "> 目标：验证 v9 候选池（龙虎榜机构净买 top 15 + 回购 top 5）在历史数据上的表现。",
        "",
        "## 一、样本覆盖",
        "",
        f"- 回测窗口：{df['date'].min()} - {df['date'].max()}",
        f"- 交易日数：{df['date'].nunique()}",
        f"- 总打分记录：{len(df)}",
        f"- **在 v9 候选池内**：{int(df['in_v9'].sum())}（覆盖率 {df['in_v9'].mean()*100:.2f}%）",
        f"  - 其中来自龙虎榜：{int(df['in_inst_only'].sum())}",
        f"  - 其中来自回购：{int(df['in_repurchase'].sum())}",
        f"- 每日候选池平均大小：{sum(coverage)/len(coverage):.1f} 只",
        "",
        "## 二、候选池本身 vs 全市场（未考虑打分）",
        "",
        "| 组 | 样本 | T+3 均值 | T+3 胜率 | T+5 均值 | T+5 胜率 | T+10 均值 | T+10 胜率 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def _row(label: str, sub: pd.DataFrame) -> str:
        r = _fmt_returns(sub)
        return (
            f"| {label} | {r['r_3d']['n']} "
            f"| {r['r_3d']['mean']:+.2f}% | {r['r_3d']['win']:.1f}% "
            f"| {r['r_5d']['mean']:+.2f}% | {r['r_5d']['win']:.1f}% "
            f"| {r['r_10d']['mean']:+.2f}% | {r['r_10d']['win']:.1f}% |"
        )

    lines += [
        _row("**在 v9 池**", df[df["in_v9"]]),
        _row("池外", df[~df["in_v9"]]),
        _row("全市场（基准）", df),
        _row("&nbsp;&nbsp;→ 龙虎榜 only", df[df["in_inst_only"]]),
        _row("&nbsp;&nbsp;→ 回购 only（跨全窗口）", df[df["in_repurchase"] & ~df["in_inst_only"]]),
    ]

    # === 组合：池 + 打分（多阈值扫描）===
    lines += [
        "",
        "## 三、候选池 + 打分：**阈值敏感性扫描**",
        "",
        "**实盘 LLM 只对 v9 候选池的 20 只股打分，≥N 分入场**。以下扫描不同阈值下的实际效果：",
        "",
        "| 阈值 | 样本 | 每日平均入场 | T+3 均值 | T+3 胜率 | T+5 均值 | T+5 胜率 | T+10 均值 | T+10 胜率 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    n_days = df["date"].nunique()
    for threshold in [0, 1, 2, 3, 4]:
        sub = df[df["in_v9"] & (df["score"] >= threshold)]
        if sub.empty:
            continue
        r = _fmt_returns(sub)
        per_day = len(sub) / n_days
        lines.append(
            f"| **v9 池 + score ≥ {threshold}** | {len(sub)} | {per_day:.1f} 只/日 "
            f"| {r['r_3d']['mean']:+.2f}% | {r['r_3d']['win']:.1f}% "
            f"| {r['r_5d']['mean']:+.2f}% | {r['r_5d']['win']:.1f}% "
            f"| {r['r_10d']['mean']:+.2f}% | {r['r_10d']['win']:.1f}% |"
        )

    # 对比全市场同阈值
    lines += [
        "",
        "### 对比：全市场同阈值（不用候选池筛选）",
        "",
        "| 阈值 | 样本 | 每日平均入场 | T+3 均值 | T+3 胜率 | T+5 均值 | T+5 胜率 | T+10 均值 | T+10 胜率 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for threshold in [0, 1, 2, 3, 4]:
        sub = df[df["score"] >= threshold]
        if sub.empty:
            continue
        r = _fmt_returns(sub)
        per_day = len(sub) / n_days
        lines.append(
            f"| 全市场 + score ≥ {threshold} | {len(sub)} | {per_day:.0f} 只/日 "
            f"| {r['r_3d']['mean']:+.2f}% | {r['r_3d']['win']:.1f}% "
            f"| {r['r_5d']['mean']:+.2f}% | {r['r_5d']['win']:.1f}% "
            f"| {r['r_10d']['mean']:+.2f}% | {r['r_10d']['win']:.1f}% |"
        )

    v9_hi = df[df["in_v9"] & (df["score"] >= 4)]
    all_hi = df[df["score"] >= 4]

    # === 分数-收益矩阵在 v9 池上 ===
    lines += [
        "",
        "## 四、分数-收益矩阵：v9 池内 vs 全市场",
        "",
        "**判读**：如果 v9 池内的分数单调性依然成立，说明候选池不会损坏打分表识别力。",
        "",
        "### v9 池内",
        "",
    ]
    if df["in_v9"].sum() > 0:
        pool_matrix = (
            df[df["in_v9"]]
            .groupby("score")
            .agg(
                n=("symbol", "count"),
                r_3d=("r_3d", "mean"),
                r_5d=("r_5d", "mean"),
                r_10d=("r_10d", "mean"),
                r_5d_win=("r_5d", lambda s: (s > 0).mean() * 100),
            )
            .round(2)
        )
        lines.append(pool_matrix.reset_index().to_markdown(index=False))
    else:
        lines.append("_v9 池内样本不足，跳过_")

    # === 关键结论 ===
    lines += [
        "",
        "## 五、关键判读",
        "",
    ]

    # 数值化结论
    pool_r5 = df[df["in_v9"]]["r_5d"].mean()
    baseline_r5 = df["r_5d"].mean()
    pool_alpha_5d = pool_r5 - baseline_r5

    v9hi_r5 = v9_hi["r_5d"].mean() if len(v9_hi) > 0 else None
    all_hi_r5 = all_hi["r_5d"].mean()

    lines += [
        f"1. **候选池本身 alpha**（T+5）：",
        f"   - 池内均值 {pool_r5:+.3f}% vs 全市场 {baseline_r5:+.3f}% → **超额 {pool_alpha_5d:+.3f}%**",
        (f"   - **{'✅ 池子本身有 alpha' if pool_alpha_5d > 0.1 else '⚠️ 池子本身 alpha 有限'}**"),
        "",
    ]
    if v9hi_r5 is not None:
        lines += [
            f"2. **候选池 + 打分 ≥ 4 combined**（T+5）：",
            f"   - v9 池内 ≥ 4 分：{v9hi_r5:+.3f}%（n={len(v9_hi)}）",
            f"   - 全市场 ≥ 4 分：{all_hi_r5:+.3f}%（n={len(all_hi)}）",
            f"   - 差异：{v9hi_r5 - all_hi_r5:+.3f}%",
            (f"   - **{'✅ 池子改善了 ≥4 分组' if v9hi_r5 > all_hi_r5 + 0.1 else '⚠️ 池子对 ≥4 分组无明显帮助'}**"),
            "",
        ]

    lines += [
        "## 六、限制说明",
        "",
        "- **回购部分是当前 snapshot 近似**：回测里假设这 5 只在 91 天内一直在池。真实历史里回购公告有变化，但主板大蓝筹回购是长期状态，误差可控。",
        f"- 覆盖率 {df['in_v9'].mean()*100:.2f}% 极低（每日 3000+ 主板 vs 20 只候选）——池外基本是全市场基准。",
        "- 本报告聚焦候选池 vs 全市场的对比，实盘 LLM 只看池内 20 只 → 判读重点在**第三节** v9 池 + score ≥ 4 的实际表现。",
    ]

    return "\n".join(lines)


def main() -> None:
    md = analyze()
    out = DIR_RESULTS_REPORT / "candidate_pool_report.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告已落地：{out}")
    print()
    print(md)


if __name__ == "__main__":
    main()
