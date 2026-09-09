"""一键跑 Phase 5 全部报表并落盘。

产出：
- backtest_data/results/report/matrix.parquet + matrix.md（增强版）
- backtest_data/results/report/threshold_sweep.parquet + threshold_sweep.md
- backtest_data/results/report/ablation.parquet + ablation.md
- backtest_data/results/report/README.md（三份报表的合集入口）

使用：python -m src.backtest.report.run_all
"""
from __future__ import annotations

from ..data_warehouse.config import DIR_RESULTS_REPORT
from .ablation import run as run_ablation
from .common import load_all_scores
from .matrix import run as run_matrix
from .threshold_sweep import run as run_threshold


def main() -> None:
    df = load_all_scores()
    print(f"加载 {df['date'].nunique()} 天 × {len(df)} 行 raw 打分数据")
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)

    # 1) 矩阵增强版
    matrix, mono, matrix_md = run_matrix(df)
    matrix.reset_index().to_parquet(DIR_RESULTS_REPORT / "matrix.parquet")
    (DIR_RESULTS_REPORT / "matrix.md").write_text(matrix_md, encoding="utf-8")

    # 2) 阈值扫描
    sweep_df, optimal, sweep_md = run_threshold(df)
    sweep_df.to_parquet(DIR_RESULTS_REPORT / "threshold_sweep.parquet")
    (DIR_RESULTS_REPORT / "threshold_sweep.md").write_text(sweep_md, encoding="utf-8")

    # 3) 信号消融
    ab, ab_md = run_ablation(df)
    ab.to_parquet(DIR_RESULTS_REPORT / "ablation.parquet")
    (DIR_RESULTS_REPORT / "ablation.md").write_text(ab_md, encoding="utf-8")

    # 合集入口
    readme = f"""# 回测报表

回测窗口：{df['date'].min()} - {df['date'].max()}（{df['date'].nunique()} 天）
总样本：{len(df)}，参与打分 {int(df['score'].notna().sum())}

## 3 份报表

1. [分数-收益矩阵 + 单调性](matrix.md) — 完整分数-收益分布，判断打分表是否有 alpha
2. [阈值敏感性扫描](threshold_sweep.md) — ≥1 到 ≥6 各阈值的表现，找最优入场分
3. [信号消融](ablation.md) — 每条打分信号的边际贡献

## 数据字段

- `matrix.parquet` — 每档分数的 n / 均值收益 / 胜率 / 标准差
- `threshold_sweep.parquet` — 各阈值下入场/非入场组表现 + 超额
- `ablation.parquet` — 每条信号消融后的超额变化
"""
    (DIR_RESULTS_REPORT / "README.md").write_text(readme, encoding="utf-8")

    print(f"\n=== 报表落地：{DIR_RESULTS_REPORT} ===")
    for f in sorted(DIR_RESULTS_REPORT.glob("*")):
        print(f"  {f.name}")

    print("\n" + "=" * 60)
    print(matrix_md)
    print("\n" + "=" * 60)
    print(sweep_md)
    print("\n" + "=" * 60)
    print(ab_md)


if __name__ == "__main__":
    main()
