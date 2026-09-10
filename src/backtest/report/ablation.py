"""(3) 信号消融：逐条移除某个打分信号后，看 ≥3 分组超额收益如何变化。

方法：不重跑 scorer——直接用已有的 s_xxx 分项字段做减法：
    new_score = total_score - s_signal_being_ablated
然后按 new_score 分组算超额。

输出：每条信号的"边际贡献"（去掉后超额下降多少）。
- 正贡献：移除后超额下降 → 该信号真的在选出好股（保留）
- 负贡献：移除后超额上升 → 该信号在拖后腿（考虑移除或反向使用）
- 零贡献：移除后基本无变化 → 该信号是噪音，可省
"""
from __future__ import annotations

import pandas as pd

from .common import SIGNAL_COLS, load_all_scores, scored_only

# 信号中文名（便于报表可读）
_SIGNAL_NAMES = {
    "s_sector": "板块资金 (已删)",
    "s_main": "个股主力资金 (已删)",
    "s_rel": "相对强势",
    "s_lhb": "龙虎榜机构",
    "s_block": "大宗交易活跃",
    "s_pullback": "回踩企稳",
    "s_val": "估值分位",
    "s_tov": "换手率反向",
    "s_div": "股息率",
    "s_macd": "MACD 金叉",
    "s_ma": "均线多头排列",
    "s_brk": "20日新高突破",
    "s_kronos": "Kronos 预测 (已删)",
}


def _excess_for_score_col(df: pd.DataFrame, score_col: str,
                          threshold: int, return_col: str) -> tuple[float, int]:
    hi = df[df[score_col] >= threshold]
    lo = df[df[score_col] < threshold]
    if len(hi) == 0 or len(lo) == 0:
        return 0.0, len(hi)
    excess = hi[return_col].mean() - lo[return_col].mean()
    return float(excess), len(hi)


def ablate(df: pd.DataFrame, threshold: int = 3, return_col: str = "r_5d") -> pd.DataFrame:
    """对每条信号，计算移除后 ≥threshold 分组的超额收益。返回 DataFrame。"""
    scored = scored_only(df).copy()
    base_excess, base_n = _excess_for_score_col(scored, "score", threshold, return_col)

    rows = [{
        "signal": "**baseline (完整打分表)**",
        "excess": round(base_excess, 3),
        "n_hi": base_n,
        "delta_excess": 0.0,
        "delta_n": 0,
    }]
    for sig in SIGNAL_COLS:
        if sig not in scored.columns:
            continue
        # 新分数 = 原总分 - 该信号分（等价于该信号不参与打分）
        scored["_new_score"] = scored["score"] - scored[sig]
        excess, n_hi = _excess_for_score_col(scored, "_new_score", threshold, return_col)
        rows.append({
            "signal": _SIGNAL_NAMES.get(sig, sig),
            "excess": round(excess, 3),
            "n_hi": n_hi,
            "delta_excess": round(excess - base_excess, 3),  # 正值=移除后变好 (信号有害)
            "delta_n": n_hi - base_n,
        })
    scored.drop(columns=["_new_score"], errors="ignore", inplace=True)
    result = pd.DataFrame(rows)
    # 按 delta_excess 降序（负 delta = 有价值信号排后）
    result = result.sort_values("delta_excess", ascending=False).reset_index(drop=True)
    return result


def format_md(ablation_df: pd.DataFrame, meta: dict, threshold: int = 3, return_col: str = "r_5d") -> str:
    lines = [
        f"# (3) 信号消融：≥{threshold} 分组 {return_col} 超额收益 变化",
        "",
        f"- 回测窗口：{meta['date_range']}",
        f"- 参与打分：{meta['n_scored']}",
        "",
        "## 字段说明",
        "",
        "对每条打分信号，把该信号从总分里减掉（不重跑打分，直接 `score - s_xxx`），",
        f"重新按 ≥{threshold} 分入场，看超额收益如何变化。",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `signal` | 被消融的信号名（baseline = 保留全部信号的基准）|",
        f"| `excess` | 消融后：`≥{threshold} 分组 {return_col} 均值 - <{threshold} 分组 {return_col} 均值`（%）|",
        f"| `n_hi` | 消融后 ≥{threshold} 分组的样本数 |",
        "| `delta_excess` | `excess - baseline_excess`。**核心指标：负值 = 移除后变差 = 信号有价值** |",
        "| `delta_n` | 消融后入场组样本数相对 baseline 的变化 |",
        "",
        "**判读规则**：",
        "- `delta_excess < -0.05%`（超额明显下降）→ 该信号有价值，**保留**",
        "- `delta_excess > +0.05%`（超额明显上升）→ 该信号在拖后腿，**考虑移除或反向**",
        "- `|delta_excess| ≤ 0.05%`（几乎无变化）→ 噪音信号，**可精简**",
        "",
        ablation_df.to_markdown(index=False),
        "",
        "## 关键结论候选",
        "",
    ]
    baseline = ablation_df[ablation_df["signal"].str.contains("baseline")].iloc[0]
    others = ablation_df[~ablation_df["signal"].str.contains("baseline")]
    valuable = others[others["delta_excess"] < -0.05]  # 移除后超额下降 > 0.05% 才算有价值
    noisy = others[others["delta_excess"].abs() <= 0.05]
    harmful = others[others["delta_excess"] > 0.05]

    if len(valuable):
        lines.append(f"**最有价值的信号** (top {min(3, len(valuable))}):")
        for _, r in valuable.tail(3).iterrows():
            lines.append(f"- {r['signal']}：移除后超额下降 {abs(r['delta_excess']):.3f}%")
    if len(harmful):
        lines.append(f"\n**可能有害的信号**:")
        for _, r in harmful.iterrows():
            lines.append(f"- {r['signal']}：移除后超额上升 {r['delta_excess']:.3f}%（考虑移除）")
    if len(noisy):
        lines.append(f"\n**基本无贡献的信号**（噪音）:")
        for _, r in noisy.iterrows():
            lines.append(f"- {r['signal']}：{r['delta_excess']:+.3f}%")
    return "\n".join(lines)


def run(df: pd.DataFrame | None = None,
        threshold: int = 3, return_col: str = "r_5d") -> tuple[pd.DataFrame, str]:
    if df is None:
        df = load_all_scores()
    ab = ablate(df, threshold=threshold, return_col=return_col)
    meta = {
        "date_range": f"{df['date'].min()} - {df['date'].max()}",
        "n_scored": int(df["score"].notna().sum()),
    }
    md = format_md(ab, meta, threshold, return_col)
    return ab, md


if __name__ == "__main__":
    ab, md = run()
    print(md)
