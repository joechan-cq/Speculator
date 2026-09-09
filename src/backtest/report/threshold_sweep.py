"""(2) 阈值敏感性扫描：≥1 / ≥2 / ≥3 / ≥4 / ≥5 分作为入场阈值分别表现。

对每个阈值：
- 入场组（≥threshold）vs 非入场组（<threshold）
- 各自 T+3/5/10 平均收益 + 胜率
- 计算超额（入场 - 非入场）
- 挑出超额收益最大的阈值作"建议最优"

意义：帮助判断策略里定的 ≥3 是不是最佳选择，还是可以更严 / 更宽。
"""
from __future__ import annotations

import pandas as pd

from .common import RETURN_COLS, load_all_scores, scored_only


def sweep(df: pd.DataFrame, thresholds: list[int] | None = None) -> pd.DataFrame:
    if thresholds is None:
        thresholds = [1, 2, 3, 4, 5, 6]
    scored = scored_only(df)
    rows = []
    for t in thresholds:
        hi = scored[scored["score"] >= t]
        lo = scored[scored["score"] < t]
        row = {"threshold": t, "n_hi": len(hi), "n_lo": len(lo)}
        for c in RETURN_COLS:
            row[f"hi_{c}"] = round(hi[c].mean(), 2) if len(hi) else None
            row[f"lo_{c}"] = round(lo[c].mean(), 2) if len(lo) else None
            excess = (hi[c].mean() - lo[c].mean()) if (len(hi) and len(lo)) else None
            row[f"excess_{c}"] = round(excess, 2) if excess is not None else None
            # 胜率
            row[f"hi_{c}_win"] = round((hi[c] > 0).mean() * 100, 2) if len(hi) else None
        rows.append(row)
    return pd.DataFrame(rows)


def find_optimal(sweep_df: pd.DataFrame, metric: str = "excess_r_5d") -> dict:
    """挑出超额最大的阈值。要求入场组样本 > 100 避免尾部噪音。"""
    valid = sweep_df[sweep_df["n_hi"] > 100]
    if valid.empty:
        return {}
    best = valid.sort_values(metric, ascending=False).iloc[0]
    return {
        "threshold": int(best["threshold"]),
        "excess_r_3d": float(best["excess_r_3d"]),
        "excess_r_5d": float(best["excess_r_5d"]),
        "excess_r_10d": float(best["excess_r_10d"]),
        "n_hi": int(best["n_hi"]),
    }


def format_md(sweep_df: pd.DataFrame, optimal: dict, meta: dict) -> str:
    lines = [
        "# (2) 阈值敏感性扫描",
        "",
        f"- 回测窗口：{meta['date_range']}",
        f"- 参与打分：{meta['n_scored']}",
        "",
        "## 字段说明",
        "",
        "对每个候选入场阈值，把打分记录切成两组：**入场组 hi（≥threshold）** 和 **非入场组 lo（<threshold）**，比较两组表现。",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `threshold` | 候选入场分数阈值（≥该值即视为入场）|",
        "| `n_hi` / `n_lo` | 入场组 / 非入场组的样本数 |",
        "| `hi_r_3d` / `lo_r_3d` | 入场组 / 非入场组的 T+3 平均收益（%）|",
        "| `excess_r_3d` | **超额收益**：`hi_r_3d - lo_r_3d`（>0 = 入场组跑赢非入场组）|",
        "| `hi_r_3d_win` | 入场组 T+3 胜率（%，收益>0 比例）|",
        "| `r_5d` / `r_10d` 系列 | 同上，只是持有期换成 T+5 / T+10 |",
        "",
        "**判读**：`excess_r_5d` 最大的阈值 = 该窗口下选股信号最强、最应该入场的档位。",
        "如果 excess 随阈值提高而稳步上升 → 打分表识别力强；反之说明高分股并没有更好。",
        "",
        "## 各阈值下的入场组 vs 非入场组表现",
        "",
        sweep_df.to_markdown(index=False),
        "",
        "## 最优阈值建议",
        "",
    ]
    if optimal:
        lines.extend([
            f"按 T+5 超额收益最大化，最优阈值：**≥{optimal['threshold']} 分**",
            f"- 入场组样本：{optimal['n_hi']}",
            f"- 超额 T+3：{optimal['excess_r_3d']:+.2f}%",
            f"- 超额 T+5：{optimal['excess_r_5d']:+.2f}%",
            f"- 超额 T+10：{optimal['excess_r_10d']:+.2f}%",
        ])
    else:
        lines.append("样本量不足，无法给出建议")
    return "\n".join(lines)


def run(df: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict, str]:
    if df is None:
        df = load_all_scores()
    sweep_df = sweep(df)
    optimal = find_optimal(sweep_df)
    meta = {
        "date_range": f"{df['date'].min()} - {df['date'].max()}",
        "n_scored": int(df["score"].notna().sum()),
    }
    md = format_md(sweep_df, optimal, meta)
    return sweep_df, optimal, md


if __name__ == "__main__":
    sweep_df, optimal, md = run()
    print(md)
