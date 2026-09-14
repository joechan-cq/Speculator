"""止损信号回测分析：反向单调（分数越高 → 未来跌得越狠 → 信号有效）。

跟 exit_signal_analysis 是同一套判读逻辑。输出 loss_signal_report.md。
"""
from __future__ import annotations

import glob

import pandas as pd

from ..data_warehouse.config import DIR_RESULTS_REPORT, WAREHOUSE_ROOT
from ..scorer.loss_signal import LOSS_SIGNAL_COLS, _SIGNAL_NAMES

DIR_LOSS_SCORES = WAREHOUSE_ROOT / "results" / "loss_scores"
RETURN_COLS = ["r_3d", "r_5d", "r_10d"]


def load_loss_scores() -> pd.DataFrame:
    files = sorted(glob.glob(str(DIR_LOSS_SCORES / "*.parquet")))
    if not files:
        raise FileNotFoundError(f"{DIR_LOSS_SCORES} 无 loss 打分结果")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def build_matrix(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby("loss_score").agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
        r_3d_win=("r_3d", lambda s: (s > 0).mean() * 100),
        r_5d_win=("r_5d", lambda s: (s > 0).mean() * 100),
        r_10d_win=("r_10d", lambda s: (s > 0).mean() * 100),
    ).round(3)


def monotonicity(matrix: pd.DataFrame) -> dict:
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
    if thresholds is None:
        thresholds = [1, 2, 3, 4, 5]
    rows = []
    for t in thresholds:
        hi = df[df["loss_score"] >= t]
        row = {"threshold": t, "n_hi": len(hi), "n_base": len(df)}
        for c in RETURN_COLS:
            row[f"hi_{c}"] = round(hi[c].mean(), 3) if len(hi) else None
            row[f"base_{c}"] = round(df[c].mean(), 3)
            excess = (hi[c].mean() - df[c].mean()) if len(hi) else None
            row[f"excess_{c}"] = round(excess, 3) if excess is not None else None
            row[f"hi_{c}_win"] = round((hi[c] > 0).mean() * 100, 2) if len(hi) else None
        rows.append(row)
    return pd.DataFrame(rows)


def ablate(df: pd.DataFrame, threshold: int = 3, return_col: str = "r_5d") -> pd.DataFrame:
    base_hi = df[df["loss_score"] >= threshold]
    base_excess = (base_hi[return_col].mean() - df[return_col].mean()) if len(base_hi) else 0.0
    rows = [{
        "signal": "**baseline (完整打分表)**",
        "excess": round(float(base_excess), 3),
        "n_hi": len(base_hi),
        "delta_excess": 0.0,
    }]
    for sig in LOSS_SIGNAL_COLS:
        if sig not in df.columns:
            continue
        new_score = df["loss_score"] - df[sig]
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
    return pd.DataFrame(rows).sort_values("delta_excess").reset_index(drop=True)


def format_report(df: pd.DataFrame) -> str:
    matrix = build_matrix(df)
    mono = monotonicity(matrix)
    sweep = threshold_sweep(df)
    ab = ablate(df)

    base_r5 = df["r_5d"].mean()

    lines = [
        "# 止损信号（11.2）回测验证报告",
        "",
        "> 目标：验证止损打分表 7 条信号能否**预测未来下跌**。",
        "> 判读标准：反向单调（分数越高，未来收益越低）→ 信号有效。",
        "",
        "## 一、样本",
        "",
        f"- 回测窗口：{df['date'].min()} - {df['date'].max()}",
        f"- 交易日数：{df['date'].nunique()}",
        f"- 打分记录（已过 veto）：{len(df)}",
        f"- 全市场 T+5 基准收益：{base_r5:+.3f}%",
        "",
        "## 二、分数-未来收益矩阵",
        "",
        matrix.reset_index().to_markdown(index=False),
        "",
        "### 反向单调性检验（皮尔逊相关系数，期望负值）",
        "",
        f"- T+3：{mono['r_3d']}",
        f"- T+5：{mono['r_5d']}",
        f"- T+10：{mono['r_10d']}",
        "",
        "**判读**：",
        "- `< -0.7` → 强反向单调",
        "- `-0.7 ~ -0.5` → 有反向单调",
        "- `-0.5 ~ 0` → 反向弱",
        "- `> 0` → 信号方向反了",
        "",
        "## 三、阈值敏感性扫描",
        "",
        sweep.to_markdown(index=False),
        "",
        "## 四、信号消融（≥3 分组 T+5 超额变化）",
        "",
        "- `delta_excess < 0` → 移除后止损更准 → **信号有害**",
        "- `delta_excess > 0` → 移除后止损变差 → **信号有价值**",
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
        lines.append("**有害信号**（移除后止损更准）：")
        for _, r in harmful.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(valuable):
        lines.append("**有价值信号**（移除后止损变差）：")
        for _, r in valuable.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(noise):
        lines.append("**噪音信号**（几乎无变化）：")
        for _, r in noise.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")

    return "\n".join(lines)


def main() -> None:
    df = load_loss_scores()
    print(f"Loaded {len(df)} loss 打分记录 across {df['date'].nunique()} days")
    report = format_report(df)
    out = DIR_RESULTS_REPORT / "loss_signal_report.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"\n报告已落地：{out}")
    print()
    print(report)


if __name__ == "__main__":
    main()
