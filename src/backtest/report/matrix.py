"""(1) 分数-收益矩阵增强版：均值 + 胜率 + 标准差 + 单调性。"""
from __future__ import annotations

import pandas as pd

from .common import RETURN_COLS, load_all_scores, scored_only


def build_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """分组统计每档分数在 T+3/5/10 三窗口的均值/胜率/标准差/中位数。"""
    scored = scored_only(df)
    agg = {"symbol": "count"}
    for c in RETURN_COLS:
        agg[c] = "mean"
    matrix = scored.groupby("score").agg(agg).rename(columns={"symbol": "n"})

    # 胜率
    for c in RETURN_COLS:
        matrix[f"{c}_win"] = scored.groupby("score")[c].apply(lambda s: (s > 0).mean() * 100)

    # 标准差
    for c in RETURN_COLS:
        matrix[f"{c}_std"] = scored.groupby("score")[c].std()

    return matrix.round(2)


def monotonicity(matrix: pd.DataFrame) -> dict:
    """单调性检验：分数 vs 平均收益的皮尔逊相关系数。"""
    scores = matrix.index.to_numpy()
    out = {}
    for c in RETURN_COLS:
        r = matrix[c].to_numpy()
        # 至少 5 档有效数据
        if len(r) >= 5:
            corr = pd.Series(scores).corr(pd.Series(r))
            out[c] = round(float(corr), 3)
        else:
            out[c] = None
    return out


def format_md(matrix: pd.DataFrame, mono: dict, meta: dict) -> str:
    lines = [
        "# (1) 分数-收益矩阵",
        "",
        f"- 回测窗口：{meta['date_range']}",
        f"- 交易日数：{meta['n_days']}",
        f"- 总样本：{meta['n_total']}（一票否决 {meta['n_veto']} / 参与打分 {meta['n_scored']}）",
        "",
        "## 字段说明",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `score` | 8.1 打分制的总分（8 条打分信号累加，含 Kronos）|",
        "| `n` | 该分数档累计样本数（跨所有股票和交易日）|",
        "| `r_3d` / `r_5d` / `r_10d` | T+3/5/10 前瞻收益均值（%）。严格 T+1 撮合：T 日出信号，T+1 开盘价买，T+1+N 开盘价卖 |",
        "| `r_3d_win` / `r_5d_win` / `r_10d_win` | 对应窗口的胜率（%，收益>0 的比例）|",
        "| `r_3d_std` / `r_5d_std` / `r_10d_std` | 对应窗口的收益标准差（%，衡量波动/稳定性）|",
        "",
        "**读表方式**：一行 = 一档分数。看均值收益是否随分数递增（单调性），"
        "同时看胜率是否也递增。理想情况下高分档收益均值高、胜率高、标准差不大。",
        "",
        "## 分数-收益 完整矩阵",
        "",
        matrix.reset_index().to_markdown(index=False),
        "",
        "## 单调性检验（皮尔逊相关系数）",
        "",
        "分数档 vs 该档平均收益的相关系数。**判读标准**：",
        "- `> 0.7` → 强单调性（分数越高收益越好）",
        "- `0.5 ~ 0.7` → 有单调性",
        "- `0 ~ 0.5` → 弱相关",
        "- `< 0` → 负相关（分数越高反而收益越差）",
        "",
        f"- T+3：{mono['r_3d']}",
        f"- T+5：{mono['r_5d']}",
        f"- T+10：{mono['r_10d']}",
    ]
    return "\n".join(lines)


def run(df: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict, str]:
    if df is None:
        df = load_all_scores()
    matrix = build_matrix(df)
    mono = monotonicity(matrix)
    meta = {
        "date_range": f"{df['date'].min()} - {df['date'].max()}",
        "n_days": int(df["date"].nunique()),
        "n_total": len(df),
        "n_veto": int(df["veto"].notna().sum()),
        "n_scored": int(df["score"].notna().sum()),
    }
    md = format_md(matrix, mono, meta)
    return matrix, mono, md


if __name__ == "__main__":
    matrix, mono, md = run()
    print(md)
