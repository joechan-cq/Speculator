"""止盈信号回测分析：验证 exit_score 与未来 T+N 收益的**反向单调性**。

判读原则（跟入场信号相反）：
- 分数越高，收益应该越低（信号预测未来跌）
- 单调性系数 T+5 < -0.5 = 强反向单调 = 信号有效
- ≥ 4 分组的 T+5 均值应显著低于全市场基准

输出：`backtest_data/results/report/exit_signal_report.md`
"""
from __future__ import annotations

import glob
from pathlib import Path

import pandas as pd

from ..data_warehouse.config import DIR_RESULTS_REPORT, WAREHOUSE_ROOT
from ..scorer.exit_signal import EXIT_SIGNAL_COLS, _SIGNAL_NAMES

DIR_EXIT_SCORES = WAREHOUSE_ROOT / "results" / "exit_scores"
RETURN_COLS = ["r_3d", "r_5d", "r_10d"]


def load_exit_scores() -> pd.DataFrame:
    files = sorted(glob.glob(str(DIR_EXIT_SCORES / "*.parquet")))
    if not files:
        raise FileNotFoundError(f"{DIR_EXIT_SCORES} 下无 exit 打分结果，先跑 exit_full_window")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def build_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """分组统计每档 exit_score 的 T+N 收益。"""
    matrix = df.groupby("exit_score").agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
        r_3d_win=("r_3d", lambda s: (s > 0).mean() * 100),
        r_5d_win=("r_5d", lambda s: (s > 0).mean() * 100),
        r_10d_win=("r_10d", lambda s: (s > 0).mean() * 100),
    ).round(3)
    return matrix


def monotonicity(matrix: pd.DataFrame) -> dict:
    """检验反向单调性（希望是负相关）。"""
    scores = matrix.index.to_numpy()
    out = {}
    for c in RETURN_COLS:
        r = matrix[c].to_numpy()
        if len(r) >= 5:
            corr = pd.Series(scores).corr(pd.Series(r))
            out[c] = round(float(corr), 3)
        else:
            out[c] = None
    return out


def threshold_sweep(df: pd.DataFrame, thresholds: list[int] | None = None) -> pd.DataFrame:
    """对每个候选止盈阈值：≥N 分组（应卖）vs 全体的收益对比。信号有效时超额应为负。"""
    if thresholds is None:
        thresholds = [1, 2, 3, 4, 5]
    rows = []
    for t in thresholds:
        hi = df[df["exit_score"] >= t]
        base = df
        row = {"threshold": t, "n_hi": len(hi), "n_base": len(base)}
        for c in RETURN_COLS:
            row[f"hi_{c}"] = round(hi[c].mean(), 3) if len(hi) else None
            row[f"base_{c}"] = round(base[c].mean(), 3)
            excess = (hi[c].mean() - base[c].mean()) if len(hi) else None
            row[f"excess_{c}"] = round(excess, 3) if excess is not None else None
            row[f"hi_{c}_win"] = round((hi[c] > 0).mean() * 100, 2) if len(hi) else None
        rows.append(row)
    return pd.DataFrame(rows)


def ablate(df: pd.DataFrame, threshold: int = 3, return_col: str = "r_5d") -> pd.DataFrame:
    """信号消融：移除某条 exit 信号后，≥threshold 分组的**负超额** 变化。

    - 反向指标：如果移除某信号后"负超额" 变小（更负）→ 信号有害
    - 如果移除某信号后"负超额" 更负 = 移除后止盈更准 = 信号有价值
    Wait actually for exit signals:
    - baseline = ≥threshold vs 全体 的 excess (期望是负值)
    - 移除信号 X 后 excess 变化 = new_excess - baseline_excess
    - 如果 new_excess < baseline_excess (更负) = 移除信号 X 后止盈更准 = X 是有害的
    - 如果 new_excess > baseline_excess (更接近 0) = 移除信号 X 后止盈不准 = X 是有价值的
    """
    base_hi = df[df["exit_score"] >= threshold]
    base_excess = (
        (base_hi[return_col].mean() - df[return_col].mean()) if len(base_hi) else 0.0
    )

    rows = [{
        "signal": "**baseline (完整打分表)**",
        "excess": round(float(base_excess), 3),
        "n_hi": len(base_hi),
        "delta_excess": 0.0,
    }]
    for sig in EXIT_SIGNAL_COLS:
        if sig not in df.columns:
            continue
        new_score = df["exit_score"] - df[sig]
        hi = df[new_score >= threshold]
        if len(hi) == 0:
            continue
        excess = hi[return_col].mean() - df[return_col].mean()
        rows.append({
            "signal": _SIGNAL_NAMES.get(sig, sig),
            "excess": round(float(excess), 3),
            "n_hi": len(hi),
            "delta_excess": round(float(excess - base_excess), 3),
        })
    result = pd.DataFrame(rows)
    # 反向排序：delta_excess 从小到大（负值大 = 移除后止盈更准 = 信号有害）
    return result.sort_values("delta_excess").reset_index(drop=True)


def format_report(df: pd.DataFrame) -> str:
    matrix = build_matrix(df)
    mono = monotonicity(matrix)
    sweep = threshold_sweep(df)
    ab = ablate(df)

    base_r5 = df["r_5d"].mean()

    lines = [
        "# 止盈信号（10.1）回测验证报告",
        "",
        "> 目标：验证止盈打分表 7 条信号能否**预测未来下跌**。",
        "> 判读标准（跟入场信号相反）：",
        "> - 分数越高，未来收益应该越低（**反向单调**）",
        "> - 单调性系数 T+5 < -0.5 → 强反向 → 信号有效",
        "> - ≥ 4 分组 T+5 均值应显著低于全市场基准（超额为负）",
        "",
        "## 一、样本",
        "",
        f"- 回测窗口：{df['date'].min()} - {df['date'].max()}",
        f"- 交易日数：{df['date'].nunique()}",
        f"- 打分记录：{len(df)}",
        f"- 全市场 T+5 基准收益：{base_r5:+.3f}%",
        "",
        "## 二、分数-未来收益矩阵",
        "",
        matrix.reset_index().to_markdown(index=False),
        "",
        "### 反向单调性检验（皮尔逊相关系数）",
        "",
        "分数分档 vs 该档平均收益的相关系数（**期望负值**）：",
        "",
        f"- T+3：{mono['r_3d']}",
        f"- T+5：{mono['r_5d']}",
        f"- T+10：{mono['r_10d']}",
        "",
        "**判读**：",
        "- `< -0.7` → **强反向单调**（信号预测下跌能力强）",
        "- `-0.7 ~ -0.5` → 有反向单调",
        "- `-0.5 ~ 0` → 反向弱",
        "- `> 0` → **信号方向反了**（分数越高反而涨得越好，止盈信号无效）",
        "",
        "## 三、阈值敏感性扫描",
        "",
        "对每个候选止盈阈值 N，看**≥ N 分组** vs 全市场基准的收益差。期望超额为**负**（分数高的组跌得多）：",
        "",
        sweep.to_markdown(index=False),
        "",
        "**判读**：`excess_r_5d` 越负 = 该阈值下止盈越准。",
        "",
        "## 四、信号消融",
        "",
        "对每条信号，从总分减去（`new_score = exit_score - s_xxx`），重新算 ≥3 分组的超额。",
        "",
        "- `delta_excess < 0`（负值更大）→ 移除后止盈更准 → **该信号有害**",
        "- `delta_excess > 0`（负值更小）→ 移除后止盈变差 → **该信号有价值**",
        "",
        ab.to_markdown(index=False),
        "",
        "### 消融结论",
        "",
    ]
    others = ab[~ab["signal"].str.contains("baseline")]
    harmful = others[others["delta_excess"] < -0.05]
    valuable = others[others["delta_excess"] > 0.05]
    noise = others[others["delta_excess"].abs() <= 0.05]

    if len(harmful):
        lines.append("**有害信号**（移除后止盈更准）：")
        for _, r in harmful.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(valuable):
        lines.append("**有价值信号**（移除后止盈变差）：")
        for _, r in valuable.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(noise):
        lines.append("**噪音信号**（几乎无变化）：")
        for _, r in noise.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")

    # 总体结论
    lines += [
        "## 五、总体结论",
        "",
    ]
    t5_mono = mono["r_5d"] or 0
    if t5_mono < -0.5:
        conclusion = "✅ **止盈信号有效**（T+5 强反向单调）"
    elif t5_mono < -0.2:
        conclusion = "⚠️ **止盈信号弱有效**（T+5 反向单调较弱）"
    else:
        conclusion = "❌ **止盈信号无效**（T+5 反向单调不成立，可能需重构打分表）"
    lines.append(f"- {conclusion}")

    threshold_4_row = sweep[sweep["threshold"] == 4]
    if not threshold_4_row.empty:
        excess = threshold_4_row.iloc[0]["excess_r_5d"]
        n_hi = threshold_4_row.iloc[0]["n_hi"]
        lines.append(f"- 策略里 `≥ 4 分市价卖` 阈值：≥4 组 T+5 超额 {excess:+.3f}%（n={n_hi}）")

    return "\n".join(lines)


def main() -> None:
    df = load_exit_scores()
    print(f"Loaded {len(df)} exit 打分记录 across {df['date'].nunique()} days")

    report = format_report(df)
    out = DIR_RESULTS_REPORT / "exit_signal_report.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"\n报告已落地：{out}")
    print()
    print(report)


if __name__ == "__main__":
    main()
