"""机构调研密集信号回测（用已落盘的 raw 数据）。

数据源：backtest_data/jgdy_raw_20260810_20260817_partial.parquet（2700 行 / 1 周）
Kline 覆盖到 20260907，前向 T+3/5/10 全部可算。
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import loaders
from ..data_warehouse.config import DIR_RESULTS_REPORT

RAW = Path("/Users/joechan/Desktop/Github/Speculator/backtest_data/jgdy_raw_20260810_20260817_partial.parquet")
FORWARD_DAYS = [3, 5, 10]
TOP_LIST = [3, 5, 10]


def _forward_return(kmap: pd.DataFrame, klist: list, buy_date: str, n: int) -> float | None:
    if buy_date not in kmap.index:
        return None
    i = klist.index(buy_date)
    if i + 1 + n >= len(klist):
        return None
    buy = kmap.iloc[i + 1]["open"]
    sell = kmap.iloc[i + 1 + n]["close"]
    if buy <= 0:
        return None
    return (sell - buy) / buy * 100


def analyze() -> str:
    raw = pd.read_parquet(RAW)
    raw = raw.rename(columns={"SECURITY_CODE": "代码", "SECURITY_NAME_ABBR": "名称",
                              "RECEIVE_START_DATE": "调研日期", "RECEIVE_OBJECT": "调研机构"})
    raw["代码"] = raw["代码"].astype(str).str.zfill(6)
    raw = raw[raw["代码"].str.startswith(("00", "60"))].copy()
    raw["调研日期"] = pd.to_datetime(raw["调研日期"]).dt.strftime("%Y%m%d")

    # 每股每日机构数（distinct 调研机构）
    agg = raw.groupby(["调研日期", "代码"]).agg(
        n_inst=("调研机构", "nunique"),
        name=("名称", "first"),
    ).reset_index()
    print(f"[agg] {len(agg)} (股,日)  跨 {agg['调研日期'].nunique()} 日")

    # 预加载 kline
    stock_list = loaders.load_stock_list()
    main = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]["symbol"].tolist()
    print(f"[load] 预载 {len(main)} 只主板 kline...")
    kline_cache = {}
    for i, sym in enumerate(main):
        if i % 500 == 0:
            print(f"  {i}/{len(main)}")
        k = loaders.load_kline(sym)
        if k.empty:
            continue
        dc = "date" if "date" in k.columns else "trade_date"
        km = k.set_index(dc)
        kline_cache[sym] = (km, list(km.index))

    # top N picks
    print("[pick] 计算 top N 组合...")
    pick_rows = []
    for buy_date, g in agg.groupby("调研日期"):
        g = g.sort_values("n_inst", ascending=False).reset_index(drop=True)
        for top_n in TOP_LIST:
            for _, r in g.head(top_n).iterrows():
                if r["代码"] not in kline_cache:
                    continue
                km, klist = kline_cache[r["代码"]]
                row = {"buy_date": buy_date, "symbol": r["代码"], "top_bucket": f"top{top_n}", "n_inst": r["n_inst"]}
                for n in FORWARD_DAYS:
                    row[f"r_{n}d"] = _forward_return(km, klist, buy_date, n)
                pick_rows.append(row)
    picks = pd.DataFrame(pick_rows)

    # baseline：所有主板同一批调研日期的均值
    print("[base] 全市场基准...")
    dates = sorted(agg["调研日期"].unique())
    base_rows = []
    for sym, (km, klist) in kline_cache.items():
        for d in dates:
            if d not in km.index:
                continue
            row = {"buy_date": d, "symbol": sym}
            for n in FORWARD_DAYS:
                row[f"r_{n}d"] = _forward_return(km, klist, d, n)
            base_rows.append(row)
    base = pd.DataFrame(base_rows)

    # 报告
    b3, b5, b10 = base["r_3d"].mean(), base["r_5d"].mean(), base["r_10d"].mean()
    bw5 = (base["r_5d"] > 0).mean() * 100

    lines = [
        "# 机构调研密集信号回测（1 周窗口）",
        "",
        f"> 数据：{RAW.name}（54/88 页，2700 行，覆盖 2026-08-11 ~ 2026-08-17）",
        f"> Kline 覆盖到 20260907，T+10 前向可算",
        f"> 主板 (股, 日) 组合数：{len(agg)}",
        "",
        "## 一、Top N vs 全市场基准",
        "",
        "| Bucket | 样本 | T+3 | T+5 | T+10 | T+5 胜率 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for bucket in ["top3", "top5", "top10"]:
        sub = picks[picks["top_bucket"] == bucket]
        lines.append(
            f"| {bucket} | {len(sub)} | {sub['r_3d'].mean():+.3f}% "
            f"| {sub['r_5d'].mean():+.3f}% | {sub['r_10d'].mean():+.3f}% "
            f"| {(sub['r_5d'] > 0).mean() * 100:.1f}% |"
        )
    lines.append(
        f"| **全市场基准** | {len(base)} | {b3:+.3f}% | {b5:+.3f}% | {b10:+.3f}% | {bw5:.1f}% |"
    )

    lines += [
        "",
        "## 二、超额收益（top - baseline）",
        "",
        "| Bucket | Δ T+3 | Δ T+5 | Δ T+10 |",
        "|---|---:|---:|---:|",
    ]
    for bucket in ["top3", "top5", "top10"]:
        sub = picks[picks["top_bucket"] == bucket]
        lines.append(
            f"| {bucket} | {sub['r_3d'].mean() - b3:+.3f}% "
            f"| {sub['r_5d'].mean() - b5:+.3f}% "
            f"| {sub['r_10d'].mean() - b10:+.3f}% |"
        )

    lines += [
        "",
        "## 三、按机构数分桶",
        "",
    ]
    top10 = picks[picks["top_bucket"] == "top10"].copy()
    top10["inst_bucket"] = pd.cut(
        top10["n_inst"],
        bins=[0, 3, 10, 30, 999],
        labels=["1-3家", "4-10家", "11-30家", ">30家"],
    )
    stats = top10.groupby("inst_bucket", observed=True).agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
    ).round(3)
    lines.append(stats.reset_index().to_markdown(index=False))

    lines += [
        "",
        "## 四、注意事项",
        "",
        "- 样本数据只有 54/88 页（前 62%，按公告日期 desc 排序，偏向最新披露）",
        "- 时间窗口仅 1 周，样本外验证需扩大窗口",
        "- 若信号显示有效，建议扩窗回测验证",
    ]
    return "\n".join(lines)


def main() -> None:
    md = analyze()
    out = DIR_RESULTS_REPORT / "jgdy_signal_analysis.md"
    DIR_RESULTS_REPORT.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"\n报告落地：{out}\n")
    print(md)


if __name__ == "__main__":
    main()
