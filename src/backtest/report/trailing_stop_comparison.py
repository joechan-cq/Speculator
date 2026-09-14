"""跟踪止损（Trailing Stop）回测对比

模拟场景：
- 假设 T 日以 open 买入
- T+1 到 T+HOLD_DAYS 每天跟踪浮盈
- 各策略决定何时卖出

策略对比：
- **baseline 不做浮盈保护**：持到 T+HOLD_DAYS 卖
- **现有 11.6**：max_pnl ≥ 3% + current < 1.5% + drop > 2% → 卖
- **Trailing k×ATR**：max_pnl - current ≥ k×ATR% → 卖（k = 1, 1.5, 2, 3）
- **Trailing 固定 %**：max_pnl - current ≥ X% → 卖（X = 1.5%, 2%, 3%）

**只统计曾经浮盈 ≥ 1% 的持仓**（trailing stop 适用场景）
"""
from __future__ import annotations

import pandas as pd

from .. import loaders
from ..data_warehouse.config import DIR_RESULTS_REPORT

BUY_DATE_START = "20260415"
BUY_DATE_END = "20260810"     # 留 15 天 buffer
HOLD_DAYS = 10                 # 每持仓最多跟 10 个交易日
ATR_WINDOW = 14
MIN_MAX_PNL = 1.0              # 曾经浮盈 ≥ 1% 才纳入统计


def _compute_atr_pct(kmap: pd.DataFrame) -> pd.Series:
    prev_close = kmap["close"].shift(1)
    tr = pd.concat([
        kmap["high"] - kmap["low"],
        (kmap["high"] - prev_close).abs(),
        (kmap["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(ATR_WINDOW).mean() / kmap["close"] * 100


def _build_sim() -> pd.DataFrame:
    """对每个 (symbol, T_buy)，跟踪 T_buy+1 到 T_buy+HOLD_DAYS 的浮盈曲线。"""
    stock_list = loaders.load_stock_list()
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]

    print(f"扫描 {len(stock_list)} 只主板股...")
    all_rows = []
    for i, sym in enumerate(stock_list["symbol"].tolist(), 1):
        if i % 500 == 0:
            print(f"  {i}/{len(stock_list)}")
        kline = loaders.load_kline(sym)
        if kline.empty or len(kline) < ATR_WINDOW + HOLD_DAYS + 5:
            continue
        date_col = "date" if "date" in kline.columns else "trade_date"
        kmap = kline.set_index(date_col)
        atr = _compute_atr_pct(kmap)

        dates = list(kmap.index)
        for buy_idx in range(ATR_WINDOW, len(dates) - HOLD_DAYS - 1):
            buy_date = dates[buy_idx]
            if not (BUY_DATE_START <= buy_date <= BUY_DATE_END):
                continue
            buy_price = kmap.iloc[buy_idx]["open"]
            if buy_price <= 0:
                continue
            atr_at_buy = float(atr.iloc[buy_idx]) if pd.notna(atr.iloc[buy_idx]) else None
            if atr_at_buy is None:
                continue

            # 跟踪 T+1 到 T+HOLD_DAYS 的收盘价 → 浮盈曲线
            pnls = []
            for d in range(1, HOLD_DAYS + 1):
                close_d = kmap.iloc[buy_idx + d]["close"]
                pnl = (close_d - buy_price) / buy_price * 100
                pnls.append(pnl)
            max_seen = pnls[0]
            max_pnls = []
            for p in pnls:
                if p > max_seen:
                    max_seen = p
                max_pnls.append(max_seen)

            all_rows.append({
                "symbol": sym,
                "buy_date": buy_date,
                "buy_price": buy_price,
                "atr_pct": atr_at_buy,
                "pnls": pnls,
                "max_pnls": max_pnls,
                "final_pnl": pnls[-1],
                "peak_pnl": max_pnls[-1],
            })
    return pd.DataFrame(all_rows)


def _strategy_baseline(row):
    return row["final_pnl"]


def _strategy_existing_11_6(row):
    """现有 11.6：max_pnl ≥ 3 且 current < 1.5 且 drop > 2 时卖当天 close"""
    for d, (p, mp) in enumerate(zip(row["pnls"], row["max_pnls"])):
        if mp >= 3.0 and p < 1.5 and (mp - p) > 2.0:
            return p
    return row["final_pnl"]


def _strategy_trailing_atr(row, k: float):
    """Trailing k×ATR：max_pnl - current ≥ k × ATR% 时卖"""
    threshold = k * row["atr_pct"]
    for d, (p, mp) in enumerate(zip(row["pnls"], row["max_pnls"])):
        if mp - p >= threshold:
            return p
    return row["final_pnl"]


def _strategy_trailing_fixed(row, drop_pct: float):
    """Trailing 固定百分比：max_pnl - current ≥ drop_pct 时卖"""
    for d, (p, mp) in enumerate(zip(row["pnls"], row["max_pnls"])):
        if mp - p >= drop_pct:
            return p
    return row["final_pnl"]


def _summarize(df, col):
    return {
        "n": len(df),
        "mean": df[col].mean(),
        "median": df[col].median(),
        "win": (df[col] > 0).mean() * 100,
    }


def analyze() -> str:
    sim = _build_sim()
    print(f"模拟持仓数：{len(sim)}")

    # 只统计曾经浮盈 ≥ MIN_MAX_PNL 的（trailing stop 场景）
    sim = sim[sim["peak_pnl"] >= MIN_MAX_PNL].copy()
    print(f"过滤到「曾浮盈 ≥ {MIN_MAX_PNL}%」样本：{len(sim)}")

    # 各策略
    strategies = {
        "baseline 不保护": ("ret_baseline", _strategy_baseline),
        "现有 11.6（3%/1.5%/2%）": ("ret_11_6", _strategy_existing_11_6),
        "Trailing 1×ATR": ("ret_t_atr1", lambda r: _strategy_trailing_atr(r, 1.0)),
        "Trailing 1.5×ATR": ("ret_t_atr1_5", lambda r: _strategy_trailing_atr(r, 1.5)),
        "Trailing 2×ATR": ("ret_t_atr2", lambda r: _strategy_trailing_atr(r, 2.0)),
        "Trailing 3×ATR": ("ret_t_atr3", lambda r: _strategy_trailing_atr(r, 3.0)),
        "Trailing 固定 1.5%": ("ret_t_f1_5", lambda r: _strategy_trailing_fixed(r, 1.5)),
        "Trailing 固定 2%": ("ret_t_f2", lambda r: _strategy_trailing_fixed(r, 2.0)),
        "Trailing 固定 3%": ("ret_t_f3", lambda r: _strategy_trailing_fixed(r, 3.0)),
    }
    for name, (col, fn) in strategies.items():
        sim[col] = sim.apply(fn, axis=1)

    lines = [
        "# 跟踪止损（Trailing Stop）回测",
        "",
        f"> 场景：T 日 open 买入 → 跟踪 T+1 到 T+{HOLD_DAYS} 的浮盈曲线 → 各策略决定何时卖",
        f"> 只统计 **曾经浮盈 ≥ {MIN_MAX_PNL}%** 的持仓（trailing stop 场景）",
        "",
        "## 一、样本",
        "",
        f"- 买入日期窗口：{BUY_DATE_START} - {BUY_DATE_END}",
        f"- 模拟持仓总数：{len(sim)}",
        f"- 平均峰值浮盈：{sim['peak_pnl'].mean():.2f}%",
        f"- 平均 ATR%：{sim['atr_pct'].mean():.2f}",
        "",
        "## 二、策略对比",
        "",
        "| 策略 | 样本 | 最终收益均值 | 中位数 | 胜率 |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, (col, _) in strategies.items():
        s = _summarize(sim, col)
        lines.append(f"| {name} | {s['n']} | {s['mean']:+.3f}% | {s['median']:+.3f}% | {s['win']:.1f}% |")

    # 按峰值浮盈分档看
    lines += [
        "",
        "## 三、按「峰值浮盈」分档",
        "",
    ]
    sim["peak_bucket"] = pd.cut(
        sim["peak_pnl"],
        bins=[0, 2, 5, 10, 15, 100],
        labels=["1-2%", "2-5%", "5-10%", "10-15%", ">15%"],
    )
    bucket = sim.groupby("peak_bucket", observed=True).agg(
        n=("peak_pnl", "count"),
        baseline=("ret_baseline", "mean"),
        r_11_6=("ret_11_6", "mean"),
        t_1atr=("ret_t_atr1", "mean"),
        t_2atr=("ret_t_atr2", "mean"),
        t_3atr=("ret_t_atr3", "mean"),
        t_f2=("ret_t_f2", "mean"),
    ).round(3)
    lines.append(bucket.reset_index().to_markdown(index=False))

    # ATR% 提示
    lines += [
        "",
        "## 四、ATR% 提示（用于理解 k×ATR 的实际阈值）",
        "",
        f"- ATR% 中位数：{sim['atr_pct'].median():.2f}%",
        f"- 1×ATR 实际阈值中位数：{sim['atr_pct'].median():.2f}%",
        f"- 2×ATR：{sim['atr_pct'].median() * 2:.2f}%",
        f"- 3×ATR：{sim['atr_pct'].median() * 3:.2f}%",
    ]
    return "\n".join(lines)


def main() -> None:
    md = analyze()
    out = DIR_RESULTS_REPORT / "trailing_stop_comparison.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告已落地：{out}")
    print()
    print(md)


if __name__ == "__main__":
    main()
