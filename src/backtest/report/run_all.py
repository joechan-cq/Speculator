"""一键跑 Phase 5 全部报表并落到单份 markdown。

产出：
- backtest_data/results/report/report.md（整合的详细报告）
- backtest_data/results/report/matrix.parquet（分数-收益矩阵原始数据）
- backtest_data/results/report/threshold_sweep.parquet（阈值扫描原始数据）
- backtest_data/results/report/ablation.parquet（信号消融原始数据）

使用：python -m src.backtest.report.run_all
"""
from __future__ import annotations

from ..data_warehouse.config import DIR_RESULTS_REPORT
from .ablation import ablate
from .common import load_all_scores, scored_only
from .matrix import build_matrix, monotonicity
from .threshold_sweep import find_optimal, sweep


def _build_meta(df) -> dict:
    scored = scored_only(df)
    return {
        "date_range": f"{df['date'].min()} - {df['date'].max()}",
        "n_days": int(df["date"].nunique()),
        "n_total": len(df),
        "n_veto": int(df["veto"].notna().sum()),
        "n_scored": int(len(scored)),
        "veto_breakdown": df["veto"].value_counts().to_dict(),
    }


def _fmt_veto_breakdown(counts: dict) -> str:
    if not counts:
        return "（无）"
    lines = ["| 原因 | 数量 |", "|---|---:|"]
    for reason, n in sorted(counts.items(), key=lambda x: -x[1]):
        if reason is None or (isinstance(reason, float)):
            continue
        lines.append(f"| {reason} | {n} |")
    return "\n".join(lines)


def _build_report_md(df, matrix, mono, sweep_df, optimal, ab, meta: dict) -> str:
    """构造单份完整报告 markdown。"""
    lines = []

    # ============ 头部：概览 ============
    lines += [
        "# A 股入场信号回测报告",
        "",
        "> 回测目的：验证 `a_share_strategy.md` 第 8.1 节打分制的**入场信号**是否有 alpha（超额收益）。",
        "> 方法：对每个 (股票, 交易日) 对算打分，按打分分组统计 T+3/5/10 前瞻收益，检验分数与收益的相关性。",
        "",
        "## 一、回测概览",
        "",
        f"- **回测窗口**：{meta['date_range']}",
        f"- **交易日数**：{meta['n_days']}",
        f"- **总样本数**：{meta['n_total']}（每个 (股票, 交易日) 一条记录）",
        f"- **一票否决**：{meta['n_veto']}（未参与打分）",
        f"- **参与打分**：{meta['n_scored']}",
        "",
        "### 一票否决拆分",
        "",
        _fmt_veto_breakdown(meta["veto_breakdown"]),
        "",
        "**一票否决规则说明**：",
        "- `st` — 名称含 ST 标签的风险股",
        "- `limit_up` — 当日涨停，无法追买",
        "- `low_price` — 股价 < 2 元，退市风险",
        "- `recent_rally_high` — 近 5 日累计涨幅 > 20%，追高风险",
        "- `low_liquidity` — 20 日均额 < 1.2 亿元（trimmed 均值），流动性不足",
        "- `turnover_overheat` — 换手率 > 20%，出货嫌疑",
        "- `loss_maker` — 亏损股（`pe_ttm` 为 NaN，回测里用它代替真实的净利润判定）",
        "- `kline_insufficient` — 历史 K 线不足 20 日",
        "",
        "---",
        "",
    ]

    # ============ 二、方法论 ============
    lines += [
        "## 二、方法论",
        "",
        "### 打分制",
        "",
        "策略里 8.1 节的每条信号独立评估：强触发 +2 / 弱触发 +1 / 反向 -1 / 其他 0。**同一条信号只取一档，累计求和得总分**。",
        "",
        "详细每条信号的触发条件与代码实现见 `src/backtest/scorer/single_day.py`。",
        "",
        "### T+N 前瞻收益（严格 T+1 撮合）",
        "",
        "- 假设在信号日 T 决定入场，**T+1 开盘价买入**",
        "- 分别在 T+1+3 / T+1+5 / T+1+10 开盘价卖出",
        "- `r_3d` = (T+4 open - T+1 open) / T+1 open × 100",
        "- 不模拟交易成本、滑点、税费——目的是**验证信号 alpha 是否存在**，而不是模拟真实收益",
        "",
        "### 判读三大指标",
        "",
        "1. **单调性检验**：分数分档 vs 平均收益的皮尔逊相关系数",
        "   - `> 0.7` 强单调性 / `0.5-0.7` 有单调性 / `< 0.5` 弱 / `< 0` 负相关",
        "2. **阈值敏感性**：不同入场阈值下的超额收益（入场组 - 非入场组）",
        "3. **信号消融**：逐条移除某信号后 ≥3 分组的超额收益变化",
        "",
        "---",
        "",
    ]

    # ============ 三、分数-收益矩阵 ============
    lines += [
        "## 三、分数-收益矩阵",
        "",
        "### 字段说明",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `score` | 打分制总分（累计得分）|",
        "| `n` | 该分数档累计样本数（跨股票 × 交易日）|",
        "| `r_3d` / `r_5d` / `r_10d` | T+3/5/10 前瞻收益均值（%）|",
        "| `r_3d_win` / `r_5d_win` / `r_10d_win` | 胜率（%，收益>0 的比例）|",
        "| `r_3d_std` / `r_5d_std` / `r_10d_std` | 收益标准差（%，衡量波动/稳定性）|",
        "",
        "**读表方式**：一行 = 一档分数。**核心看两点**：",
        "- 均值收益是否随分数递增（打分表识别 alpha 的能力）",
        "- 胜率是否也递增（识别力的稳定性）",
        "",
        "理想情况：高分档收益均值高、胜率高、标准差不大。",
        "",
        "### 完整矩阵",
        "",
        matrix.reset_index().to_markdown(index=False),
        "",
        "### 单调性检验（皮尔逊相关系数）",
        "",
        "**分数档 vs 该档平均收益的相关系数**：",
        "",
        f"- **T+3**：{mono['r_3d']}",
        f"- **T+5**：{mono['r_5d']}",
        f"- **T+10**：{mono['r_10d']}",
        "",
        "**判读标准**：",
        "- `> 0.7` → **强单调性**（分数越高收益越好，打分表识别力强）",
        "- `0.5 ~ 0.7` → **有单调性**（可接受）",
        "- `0 ~ 0.5` → 弱相关（识别力有限）",
        "- `< 0` → **负相关**（分数越高反而收益越差，打分表反向失效）",
        "",
        "**注意**：极端高分档（如 ≥ 10 分）样本量通常很小（个位数），个别异常值会拉扯皮尔逊系数。判读时应结合完整矩阵一起看，重点关注**中间分数档的连续单调性**。",
        "",
        "---",
        "",
    ]

    # ============ 四、阈值敏感性扫描 ============
    lines += [
        "## 四、阈值敏感性扫描",
        "",
        "### 字段说明",
        "",
        "对每个候选入场阈值，把打分记录切成两组：**入场组 hi（≥threshold）** 和 **非入场组 lo（<threshold）**，比较两组表现。",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `threshold` | 候选入场分数阈值（≥该值即视为入场）|",
        "| `n_hi` / `n_lo` | 入场组 / 非入场组样本数 |",
        "| `hi_r_3d` / `lo_r_3d` | 两组各自的 T+3 平均收益（%）|",
        "| `excess_r_3d` | **超额收益**：`hi_r_3d - lo_r_3d`（>0 = 入场组跑赢非入场组）|",
        "| `hi_r_3d_win` | 入场组 T+3 胜率（%）|",
        "| `r_5d` / `r_10d` 系列 | 同上，只是持有期换成 T+5 / T+10 |",
        "",
        "**判读**：`excess_r_5d` 最大的阈值 = 该窗口下选股信号最强、最应该入场的档位。",
        "",
        "- 如果 `excess` 随阈值提高而稳步上升 → 打分表识别力强，可以定较高的入场阈值",
        "- 如果 `excess` 平坦或下降 → 高分股并没有更好，打分表边际价值弱",
        "",
        "### 各阈值对比",
        "",
        sweep_df.to_markdown(index=False),
        "",
        "### 最优阈值建议",
        "",
    ]
    if optimal:
        lines += [
            f"按 T+5 超额收益最大化，**最优阈值 = ≥ {optimal['threshold']} 分**：",
            "",
            f"- 入场组样本：{optimal['n_hi']}",
            f"- 超额 T+3：{optimal['excess_r_3d']:+.2f}%",
            f"- 超额 T+5：{optimal['excess_r_5d']:+.2f}%",
            f"- 超额 T+10：{optimal['excess_r_10d']:+.2f}%",
            "",
            "**注意**：阈值提高时入场组样本骤减，若样本 < 200 则统计置信度打折，尾部结论应保守解读。",
        ]
    else:
        lines += ["样本量不足（所有候选阈值 `n_hi` < 100），无法给出建议。"]
    lines += ["", "---", ""]

    # ============ 五、信号消融 ============
    lines += [
        "## 五、信号消融（每条打分的边际贡献）",
        "",
        "### 字段说明",
        "",
        "对每条打分信号，把该信号从总分里减掉（不重跑打分，直接 `score - s_xxx`），重新按 ≥3 分入场，看超额收益如何变化。",
        "",
        "| 列 | 含义 |",
        "|---|---|",
        "| `signal` | 被消融的信号名（`baseline` = 保留全部信号的基准）|",
        "| `excess` | 消融后：`≥3 分组 r_5d 均值 - <3 分组 r_5d 均值`（%）|",
        "| `n_hi` | 消融后 ≥3 分组的样本数 |",
        "| `delta_excess` | `excess - baseline_excess`。**核心指标：负值 = 移除后变差 = 信号有价值** |",
        "| `delta_n` | 消融后入场组样本数相对 baseline 的变化 |",
        "",
        "**判读规则**：",
        "- `delta_excess < -0.05%`（超额明显下降）→ 该信号**有价值，应保留**",
        "- `delta_excess > +0.05%`（超额明显上升）→ 该信号**在拖后腿**，考虑移除或反向使用",
        "- `|delta_excess| ≤ 0.05%`（几乎无变化）→ 信号是**噪音**，可精简掉",
        "",
        "**消融陷阱警示**：",
        "- 每删一次最大拖累后，下一层信号又会暴露成新拖累",
        "- 无限精简会走到只剩 1 条信号（价值最强的那条）",
        "- 停止标准建议：打分表信号 ≤ 5 条时慎删；≥入场阈值样本数 < 1000 时慎删；单调性 T+5 < 0.6 时慎删",
        "",
        "### 消融结果",
        "",
        ab.to_markdown(index=False),
        "",
    ]

    # 消融结论分类
    others = ab[~ab["signal"].str.contains("baseline")]
    valuable = others[others["delta_excess"] < -0.05]
    harmful = others[others["delta_excess"] > 0.05]
    noisy = others[others["delta_excess"].abs() <= 0.05]

    lines += ["### 消融结论分类", ""]
    if len(valuable):
        lines.append("**最有价值的信号**（移除后超额下降）：")
        for _, r in valuable.tail(5).iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(harmful):
        lines.append("**可能有害的信号**（移除后超额上升）：")
        for _, r in harmful.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")
    if len(noisy):
        lines.append("**基本无贡献的信号**（噪音）：")
        for _, r in noisy.iterrows():
            lines.append(f"- {r['signal']}：`delta_excess = {r['delta_excess']:+.3f}%`")
        lines.append("")

    lines += ["---", ""]

    # ============ 六、总结 ============
    lines += [
        "## 六、总结与使用建议",
        "",
        "### 核心结论",
        "",
        f"- 数据量：**{meta['n_scored']}** 条打分记录（{meta['n_days']} 交易日 × 约 {meta['n_scored'] // max(meta['n_days'], 1)} 只/日）",
        f"- T+5 单调性系数：**{mono['r_5d']}**",
        f"- 最优入场阈值：{'≥ ' + str(optimal['threshold']) + ' 分' if optimal else '样本不足'}",
        f"- ≥3 分组基准超额（消融 baseline）：**{ab[ab['signal'].str.contains('baseline')].iloc[0]['excess']:+.3f}%**（T+5）",
        "",
        "### 数据文件",
        "",
        "本报告的原始数据存 parquet，便于二次分析：",
        "",
        "- `matrix.parquet` — 分数-收益矩阵",
        "- `threshold_sweep.parquet` — 阈值扫描",
        "- `ablation.parquet` — 信号消融",
        "",
        "以及每日打分明细：`../scores/YYYYMMDD.parquet`（每股一行，含各分项 + T+N 收益）。",
    ]

    return "\n".join(lines)


def main() -> None:
    df = load_all_scores()
    print(f"加载 {df['date'].nunique()} 天 × {len(df)} 行 raw 打分数据")
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)

    meta = _build_meta(df)
    matrix = build_matrix(df)
    mono = monotonicity(matrix)
    sweep_df = sweep(df)
    optimal = find_optimal(sweep_df)
    ab = ablate(df)

    # parquet 数据（供二次分析）
    matrix.reset_index().to_parquet(DIR_RESULTS_REPORT / "matrix.parquet")
    sweep_df.to_parquet(DIR_RESULTS_REPORT / "threshold_sweep.parquet")
    ab.to_parquet(DIR_RESULTS_REPORT / "ablation.parquet")

    # 单份完整报告
    report_md = _build_report_md(df, matrix, mono, sweep_df, optimal, ab, meta)
    (DIR_RESULTS_REPORT / "report.md").write_text(report_md, encoding="utf-8")

    # 清理旧的分片文件（保留 parquet 供程序读取）
    for old in ("matrix.md", "threshold_sweep.md", "ablation.md", "README.md",
                "veto_counts.parquet", "threshold_summary.parquet"):
        p = DIR_RESULTS_REPORT / old
        if p.exists():
            p.unlink()

    print(f"\n=== 报表落地：{DIR_RESULTS_REPORT} ===")
    for f in sorted(DIR_RESULTS_REPORT.glob("*")):
        print(f"  {f.name}")
    print()
    print(report_md)


if __name__ == "__main__":
    main()
