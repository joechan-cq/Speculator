"""止损策略对比回测

模拟持仓：假设 T-5 日开盘价买入，T 日决策，未止损则持有到 T+5 日开盘价卖出。

四个策略对比：
- **baseline 无止损**：全部持有到 T+5
- **现有打分制**：≤-8% 无条件 / -5~-8% loss_score≥4 / -3~-5% loss_score≥3 / -2~0% loss_score≥4
- **方案 A 三层**：≤-8% 无条件 / -3~-8% + l_rel==1（相对强势跑输）
- **方案 B 极简纪律**：≤-8% 无条件 / -5~-8% + 全市场 5 日累跌 > 3%

判读：**最终收益均值 越高 = 策略越好**（止损帮助更大）
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import loaders
from ..data_warehouse.config import DIR_RESULTS_REPORT, WAREHOUSE_ROOT

DIR_LOSS_SCORES = WAREHOUSE_ROOT / "results" / "loss_scores"

BUY_LOOKBACK = 5     # T-5 日买入
HOLD_DAYS = 5        # T 日决策后再持 5 天
HARD_STOP_PCT = -8.0  # 无条件止损（固定版）

# ATR 动态止损参数
ATR_WINDOW = 14      # ATR 计算窗口
ATR_K = 2.0          # 硬止损 = -k × ATR%
ATR_STOP_MIN = -3.0  # ATR 硬止损最严（低波动股不能太严）
ATR_STOP_MAX = -12.0 # ATR 硬止损最松（高波动股不能没止损）


def _load_loss_scores() -> pd.DataFrame:
    """加载全部 loss 打分记录（含 l_main, l_rel 等分项 + loss_score）。"""
    frames = []
    for f in sorted(DIR_LOSS_SCORES.glob("*.parquet")):
        frames.append(pd.read_parquet(f))
    df = pd.concat(frames, ignore_index=True)
    df["date"] = df["date"].astype(str)
    df["symbol"] = df["symbol"].astype(str)
    return df


def _load_market_5d_cum() -> dict[str, float]:
    """每日的市场 5 日累计涨跌（等权全市场 pct_change × 5 日窗口）。用作方案 B 触发。"""
    val = loaders.load_valuation_all(
        cols=("trade_date", "symbol", "close")
    ).copy()
    val = val.sort_values(["symbol", "trade_date"])
    val["pct"] = val.groupby("symbol")["close"].pct_change() * 100
    # 每日等权均涨
    daily_market = val.groupby("trade_date")["pct"].mean().dropna()
    # 5 日累计（连乘再减一）
    daily_market_frac = daily_market / 100 + 1
    rolling_5d = daily_market_frac.rolling(BUY_LOOKBACK).apply(lambda x: x.prod() - 1, raw=True) * 100
    return rolling_5d.dropna().to_dict()


def _build_simulation_frame() -> pd.DataFrame:
    """对每个 (symbol, T)，模拟"T-5 日买入" 场景，算出：
    - buy_price / t_open / future_open
    - drawdown_at_t（浮亏%）
    - future_return_if_hold（不止损的话最终收益%）
    - 关联 loss_scores 里的 l_rel / loss_score / r_5d
    """
    print("加载 loss_scores...")
    loss_df = _load_loss_scores()

    print("加载市场 5 日累涨...")
    market_5d = _load_market_5d_cum()

    print("加载 kline 并模拟持仓（含 ATR% 计算）...")
    rows = []
    total = loss_df["symbol"].nunique()
    for i, symbol in enumerate(loss_df["symbol"].unique(), 1):
        if i % 500 == 0:
            print(f"  {i}/{total}")
        kline = loaders.load_kline(symbol)
        if kline.empty:
            continue
        date_col = "date" if "date" in kline.columns else "trade_date"
        kmap = kline.set_index(date_col)

        # 预算全表的 TR/ATR 序列（一次算好，避免重复）
        prev_close = kmap["close"].shift(1)
        tr = pd.concat([
            kmap["high"] - kmap["low"],
            (kmap["high"] - prev_close).abs(),
            (kmap["low"] - prev_close).abs(),
        ], axis=1).max(axis=1)
        atr_series = tr.rolling(ATR_WINDOW).mean()
        atr_pct_series = atr_series / kmap["close"] * 100

        sub = loss_df[loss_df["symbol"] == symbol]
        for _, r in sub.iterrows():
            t_date = r["date"]
            if t_date not in kmap.index:
                continue
            idx = list(kmap.index).index(t_date)
            if idx < max(BUY_LOOKBACK, ATR_WINDOW) or idx + HOLD_DAYS >= len(kmap):
                continue
            buy_price = kmap.iloc[idx - BUY_LOOKBACK]["open"]
            t_open = kmap.iloc[idx]["open"]
            future_open = kmap.iloc[idx + HOLD_DAYS]["open"]
            if buy_price <= 0:
                continue
            drawdown = (t_open - buy_price) / buy_price * 100
            future_return = (future_open - buy_price) / buy_price * 100
            atr_pct = float(atr_pct_series.iloc[idx]) if idx < len(atr_pct_series) else None

            rows.append({
                "date": t_date,
                "symbol": symbol,
                "buy_price": buy_price,
                "t_open": t_open,
                "future_open": future_open,
                "drawdown_pct": drawdown,
                "future_return_pct": future_return,
                "l_rel": r["l_rel"],
                "loss_score": r["loss_score"],
                "market_5d_cum": market_5d.get(t_date, 0.0),
                "atr_pct": atr_pct,
            })
    return pd.DataFrame(rows)


def _strategy_baseline(row) -> float:
    """不止损，持有到 T+5。"""
    return row["future_return_pct"]


def _strategy_existing(row) -> float:
    """现有打分制止损：≤-8% 无条件 / -5~-8% ≥4 / -3~-5% ≥3 / -2~0% ≥4。"""
    dd = row["drawdown_pct"]
    score = row["loss_score"]
    if dd <= HARD_STOP_PCT:
        return dd  # 卖，锁定当前浮亏
    if -8 < dd <= -5 and score >= 4:
        return dd
    if -5 < dd <= -3 and score >= 3:
        return dd
    if -2 < dd <= 0 and score >= 4:
        return dd
    # 持有到 T+5
    return row["future_return_pct"]


def _strategy_a(row) -> float:
    """方案 A 三层：≤-8% 无条件 / -3~-8% + l_rel==1（相对强势跑输）。"""
    dd = row["drawdown_pct"]
    if dd <= HARD_STOP_PCT:
        return dd
    if -8 < dd <= -3 and row["l_rel"] == 1:
        return dd
    return row["future_return_pct"]


def _strategy_b(row) -> float:
    """方案 B 极简纪律：≤-8% 无条件 / -5~-8% + 市场 5 日累跌 > 3%。"""
    dd = row["drawdown_pct"]
    if dd <= HARD_STOP_PCT:
        return dd
    if -8 < dd <= -5 and row["market_5d_cum"] < -3:
        return dd
    return row["future_return_pct"]


def _atr_hard_stop(row) -> float:
    """算 ATR 动态硬止损阈值：-k × ATR%，clamped [-12%, -3%]。"""
    atr = row.get("atr_pct")
    if atr is None or pd.isna(atr) or atr <= 0:
        return HARD_STOP_PCT
    stop = -ATR_K * atr
    return max(ATR_STOP_MAX, min(ATR_STOP_MIN, stop))


def _strategy_a2_atr(row) -> float:
    """方案 A2：三层 + ATR 动态硬止损（替换固定 -8%）。
    - 硬止损 = -2 × ATR%，clamped [-12, -3]
    - 中间档（硬止损, -3%] + 相对强势跑输 → 挂 ×1.005
    """
    dd = row["drawdown_pct"]
    hard_stop = _atr_hard_stop(row)
    if dd <= hard_stop:
        return dd
    if hard_stop < dd <= -3 and row["l_rel"] == 1:
        return dd
    return row["future_return_pct"]


def _strategy_a_plus(row) -> float:
    """方案 A+ (三层 + 大盘系统性风险)：
    - 大盘急跌（近 5 日累跌 > 5%）→ 硬止损从 -8% 收紧到 -5%
    - 中间档 -3~<硬止损> + 相对强势跑输 → 挂 ×1.005
    """
    dd = row["drawdown_pct"]
    # 大盘急跌收紧阈值
    hard_stop = -5.0 if row["market_5d_cum"] < -5.0 else HARD_STOP_PCT
    if dd <= hard_stop:
        return dd
    if hard_stop < dd <= -3 and row["l_rel"] == 1:
        return dd
    return row["future_return_pct"]


def _summarize(df: pd.DataFrame, strategy_col: str) -> dict:
    """算某策略的关键指标。"""
    return {
        "n": len(df),
        "mean_return": df[strategy_col].mean(),
        "median_return": df[strategy_col].median(),
        "win_rate": (df[strategy_col] > 0).mean() * 100,
        "n_sold": int((df[strategy_col] != df["future_return_pct"]).sum()),
        "avoided_loss_avg": (
            df[df[strategy_col] != df["future_return_pct"]]["future_return_pct"].mean()
            - df[df[strategy_col] != df["future_return_pct"]][strategy_col].mean()
            if (df[strategy_col] != df["future_return_pct"]).sum() > 0
            else 0
        ),
    }


def analyze() -> str:
    sim = _build_simulation_frame()
    print(f"模拟持仓样本（全部，含浮盈/浮亏）: {len(sim)}")
    n_loss = int((sim["drawdown_pct"] <= 0).sum())
    print(f"其中浮亏样本: {n_loss}（占 {n_loss/len(sim)*100:.1f}%）")

    # 每个策略算最终收益
    sim["ret_baseline"] = sim.apply(_strategy_baseline, axis=1)
    sim["ret_existing"] = sim.apply(_strategy_existing, axis=1)
    sim["ret_a"] = sim.apply(_strategy_a, axis=1)
    sim["ret_a_plus"] = sim.apply(_strategy_a_plus, axis=1)
    sim["ret_a2_atr"] = sim.apply(_strategy_a2_atr, axis=1)
    sim["ret_b"] = sim.apply(_strategy_b, axis=1)
    sim["atr_hard_stop"] = sim.apply(_atr_hard_stop, axis=1)

    strategies = {
        "无止损 baseline": "ret_baseline",
        "现有打分制": "ret_existing",
        "方案 A（三层，相对强势跑输 + 硬止损 -8%）": "ret_a",
        "方案 A+（A + 大盘急跌收紧到 -5%）": "ret_a_plus",
        "方案 A2 (ATR 动态硬止损, k=2 clamped [-3, -12])": "ret_a2_atr",
        "方案 B（极简纪律，市场 5 日跌 + 硬止损 -8%）": "ret_b",
    }

    lines = [
        "# 止损策略对比回测报告",
        "",
        "> 模拟场景：假设 **T-5 日以开盘价买入**，T 日决策，未止损则持有到 T+5 日开盘价卖出。",
        "> **覆盖全部持仓（含浮盈/浮亏）**，反映真实策略的平均表现。",
        "> 硬止损阈值：**≤ -8%**（无条件市价卖）。",
        "",
        "## 一、样本",
        "",
        f"- 回测窗口：{sim['date'].min()} - {sim['date'].max()}",
        f"- 全部模拟持仓：{len(sim)}",
        f"- 其中浮亏样本：{n_loss}（{n_loss/len(sim)*100:.1f}%）",
        f"- 全体平均起始 drawdown：{sim['drawdown_pct'].mean():.2f}%",
        "",
        "## 二、策略对比",
        "",
        "| 策略 | 触发止损次数 | 最终收益均值 | 中位数 | 胜率 | 每次止损避免损失 |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for name, col in strategies.items():
        s = _summarize(sim, col)
        lines.append(
            f"| {name} | {s['n_sold']} | {s['mean_return']:+.3f}% "
            f"| {s['median_return']:+.3f}% | {s['win_rate']:.1f}% "
            f"| {s['avoided_loss_avg']:+.3f}% |"
        )

    # 关键判读
    lines += [
        "",
        "## 三、判读",
        "",
        "**核心指标**：**最终收益均值**（越高越好）",
        "",
        "- 如果止损策略的收益均值**低于**无止损 baseline → 止损帮倒忙（卖飞反弹）",
        "- 如果**高于** baseline → 止损帮到了（避免了更深亏损）",
        "",
        "**避免损失均值**：每次触发止损时，锁定的浮亏 vs 不卖的话 T+5 收益的差异",
        "- 正值 → 卖了后不卖会更亏 → 卖是对的",
        "- 负值 → 卖了后不卖反而涨 → 卖飞",
        "",
        "## 四、分档细看：按起始浮亏区间拆",
        "",
    ]

    # 按浮亏区间分组，看每档下各策略的收益
    sim["dd_bucket"] = pd.cut(
        sim["drawdown_pct"],
        bins=[-100, -8, -5, -3, -2, 0],
        labels=["≤-8%", "-8~-5%", "-5~-3%", "-3~-2%", "-2~0%"],
    )
    bucket_stats = sim.groupby("dd_bucket", observed=True).agg(
        n=("drawdown_pct", "count"),
        baseline=("ret_baseline", "mean"),
        existing=("ret_existing", "mean"),
        方案A=("ret_a", "mean"),
        方案A_plus=("ret_a_plus", "mean"),
        方案A2_ATR=("ret_a2_atr", "mean"),
        方案B=("ret_b", "mean"),
    ).round(3)
    lines.append(bucket_stats.reset_index().to_markdown(index=False))

    # ATR% 分布 & 对应硬止损
    lines += [
        "",
        "## 五、ATR% 分布与动态硬止损",
        "",
        "**每股 ATR% 分布**（用于校准 k=2 是否合适）：",
        "",
    ]
    atr_desc = sim["atr_pct"].describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
    lines.append("```")
    lines.append(str(atr_desc.round(2)))
    lines.append("```")
    lines += [
        "",
        "**动态硬止损分布**：",
        "",
    ]
    stop_desc = sim["atr_hard_stop"].describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
    lines.append("```")
    lines.append(str(stop_desc.round(2)))
    lines.append("```")
    return "\n".join(lines)


def main() -> None:
    md = analyze()
    out = DIR_RESULTS_REPORT / "loss_strategy_comparison.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告已落地：{out}")
    print()
    print(md)


if __name__ == "__main__":
    main()
