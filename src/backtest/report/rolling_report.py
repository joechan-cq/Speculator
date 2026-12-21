"""四策略统一回测报告：全时段 + 2 周滑动窗口。

策略口径（与 strategy_scan_tool.py / a_share_strategy.md 严格一致）：
- 短持深度：s_val>=1 & s_div>=1 & s_rsi>=1 & rsi14<26 & pb_pct_36m<=60，无 veto
- 短持标准：s_val>=1 & s_div>=1 & s_rsi>=1 & 26<=rsi14<30 & pb_pct_36m<=60，无 veto
- 组合 Top-3：按深度→标准优先级每日取前 3 只（深度 rsi14 升序，标准 PE 分位升序）
- 抄底 B：(T-1 日) cum_pct_20d<-15 & body_pct>60 & is_bullish & pe_pct_36m<30；(T 日) 无 veto
- 避险：白名单 601899，T+20 死持 or 期间 -8% 止损先触发为准

滑动窗口：10 交易日为一窗（≈2 周），步长 5 日。
每窗口输出 n/WR/AVG/PL；汇总报告 WR 中位、WR>50% 占比、AVG 中位。
"""
from __future__ import annotations
import glob
from pathlib import Path
import pandas as pd
import numpy as np

SCORES_DIR = Path('backtest_data/results/scores')
KLINE_DIR = Path('backtest_data/kline')
HEDGE_WHITELIST = ['601288', '601939', '601398', '600900']  # 农行 + 建行 + 工行 + 长江电力（熊市验证低 Beta 真避险）
WINDOW = 10
STEP = 5


# ==================== 工具函数 ====================

def _stat_full(sub: pd.DataFrame, col: str) -> dict:
    s = sub[col].dropna()
    if len(s) == 0:
        return {'n': 0}
    w, l = s[s > 0], s[s < 0]
    pl = w.mean() / abs(l.mean()) if len(w) and len(l) else np.nan
    return {
        'n': len(s),
        'wr': round((s > 0).mean() * 100, 1),
        'avg': round(s.mean(), 2),
        'pl': round(float(pl), 2) if not np.isnan(pl) else None,
    }


def _rolling_stats(sub: pd.DataFrame, ret_col: str) -> pd.DataFrame:
    """按 signal_date 分组，10 日窗口 5 日步长。"""
    dates = sorted(sub['date'].unique())
    records = []
    for i in range(0, max(0, len(dates) - WINDOW + 1), STEP):
        win_dates = dates[i:i + WINDOW]
        win = sub[sub['date'].isin(win_dates)]
        if len(win) < 3:
            continue
        s = win[ret_col].dropna()
        if len(s) < 3:
            continue
        w, l = s[s > 0], s[s < 0]
        pl = w.mean() / abs(l.mean()) if len(w) and len(l) else np.nan
        records.append({
            'win_start': win_dates[0],
            'win_end': win_dates[-1],
            'n': len(s),
            'wr': round((s > 0).mean() * 100, 1),
            'avg': round(s.mean(), 2),
            'pl': round(float(pl), 2) if not np.isnan(pl) else None,
        })
    return pd.DataFrame(records)


def _stability_summary(wins: pd.DataFrame) -> dict:
    if wins.empty:
        return {'n_windows': 0}
    wr = wins['wr'].dropna()
    avg = wins['avg'].dropna()
    pl = wins['pl'].dropna()
    return {
        'n_windows': len(wins),
        'wr_median': round(wr.median(), 1) if len(wr) else None,
        'wr_gt50_pct': round((wr > 50).mean() * 100, 1) if len(wr) else None,
        'avg_median': round(avg.median(), 2) if len(avg) else None,
        'avg_gt0_pct': round((avg > 0).mean() * 100, 1) if len(avg) else None,
        'pl_median': round(pl.median(), 2) if len(pl) else None,
    }


# ==================== 策略命中集构造 ====================

def _load_scores() -> pd.DataFrame:
    files = sorted(glob.glob(str(SCORES_DIR / '*.parquet')))
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df['symbol'] = df['symbol'].astype(str).str.zfill(6)
    df['date'] = df['date'].astype(str)
    return df


def short_deep_hits(df: pd.DataFrame) -> pd.DataFrame:
    """短持深度（优先级 #1）：s_val>=1 & s_div>=1 & s_rsi>=1 & rsi14<26 & pb_pct<=60 & s_block!=1 & !veto

    2026-12-04：加 s_block!=1（大宗交易活跃为反指）。深度超卖股大宗活跃=减持/出货，剔后 T+5 WR +2.3pct。
    """
    return df[
        (df['s_val'] >= 1) & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] < 26) & (df['pb_percentile_36m'] <= 60)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ].copy()


def short_standard_hits(df: pd.DataFrame) -> pd.DataFrame:
    """短持标准（优先级 #2）：s_val>=1 & s_div>=1 & s_rsi>=1 & 26<=rsi14<30 & pb_pct<=60 & s_block!=1 & !veto

    2026-12-04：加 s_block!=1（大宗交易活跃为反指），剔后 T+3 WR +2.4pct。
    """
    return df[
        (df['s_val'] >= 1) & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] >= 26) & (df['rsi14'] < 30) & (df['pb_percentile_36m'] <= 60)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ].copy()


def middle_value_hits(df: pd.DataFrame) -> pd.DataFrame:
    """中持深值（优先级 #3）：1≤PE 分位<10 & s_div≥1 & 26<=rsi14<35 & !veto（不要求 PB）

    2026-12-21 加 PE≥1 下限：信号回测 PE<1 占 53% 样本，T+5 WR 拖低；剔后 n 1540→718、
    T+5 WR 54.9%→57.6%（+2.7pct），T+10 PL 1.80→1.99。
    """
    return df[
        (df['pe_percentile_36m'] >= 1) & (df['pe_percentile_36m'] < 10)
        & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] >= 26) & (df['rsi14'] < 35)
        & df['veto'].isna()
    ].copy()


def combined_top3(df: pd.DataFrame, limit: int = 3) -> pd.DataFrame:
    """三档优先级填充：每日按 深度→标准→中持深值 顺序取前 limit 只。

    排序：
      - 深度：按 rsi14 升序
      - 标准：按 pe_percentile_36m 升序
      - 中持深值：按 pe_percentile_36m 升序
    同股同日多档命中按优先级高的保留（去重）。
    """
    deep = short_deep_hits(df).copy()
    std = short_standard_hits(df).copy()
    mv = middle_value_hits(df).copy()
    deep['_tier'] = 1
    std['_tier'] = 2
    mv['_tier'] = 3
    # 去重：优先级高的保留
    deep_idx = deep.set_index(['date', 'symbol']).index
    std = std[~std.set_index(['date', 'symbol']).index.isin(deep_idx)]
    std_idx = std.set_index(['date', 'symbol']).index
    mv = mv[~mv.set_index(['date', 'symbol']).index.isin(deep_idx)]
    mv = mv[~mv.set_index(['date', 'symbol']).index.isin(std_idx)]

    deep = deep.assign(_rank_key=deep['rsi14'])
    std = std.assign(_rank_key=std['pe_percentile_36m'].fillna(100.0))
    mv = mv.assign(_rank_key=mv['pe_percentile_36m'].fillna(100.0))

    all_hits = pd.concat([deep, std, mv], ignore_index=True)
    all_hits = all_hits.sort_values(['date', '_tier', '_rank_key'])
    picked = all_hits.groupby('date').head(limit).copy()
    return picked


def dipbuy_hits(df: pd.DataFrame) -> pd.DataFrame:
    """抄底 B：T-1 日信号 + T 日 veto 过滤。

    用 shift(1) 拿 T-1 日的 cum_pct_20d / body_pct / is_bullish / pe_pct_36m。
    """
    required = ['cum_pct_20d', 'body_pct', 'is_bullish', 'pe_percentile_36m']
    if not all(c in df.columns for c in required):
        print('[warn] 抄底 B 回测缺字段，跳过')
        return pd.DataFrame()
    df_sorted = df.sort_values(['symbol', 'date']).copy()
    for c in required:
        df_sorted[f'{c}_t1'] = df_sorted.groupby('symbol')[c].shift(1)
    hits = df_sorted[
        (df_sorted['cum_pct_20d_t1'] < -15)
        & (df_sorted['body_pct_t1'] > 60)
        & (df_sorted['is_bullish_t1'] == True)
        & (df_sorted['pe_percentile_36m_t1'] < 30)
        & df_sorted['veto'].isna()
    ].copy()
    return hits


def hedge_hits() -> pd.DataFrame:
    """避险：白名单 3 只，每个 signal_date 一条，T+20 死持 or -8% 止损先触发。

    返回字段：date / symbol / r_hedge （实际策略收益%）
    """
    cal = pd.read_parquet('backtest_data/meta/trade_cal.parquet')
    col = 'cal_date' if 'cal_date' in cal.columns else cal.columns[0]
    cal_list = sorted(cal[col].astype(str).tolist())
    # 回测窗口：和 scores 对齐
    score_dates = sorted({Path(f).stem for f in glob.glob(str(SCORES_DIR / '*.parquet'))})
    if not score_dates:
        return pd.DataFrame()
    start, end = score_dates[0], score_dates[-1]

    records = []
    for sym in HEDGE_WHITELIST:
        kf = KLINE_DIR / f'{sym}.parquet'
        if not kf.exists():
            continue
        k = pd.read_parquet(kf, columns=['trade_date', 'open', 'high', 'low', 'close']).sort_values('trade_date')
        k['trade_date'] = k['trade_date'].astype(str)
        k = k.set_index('trade_date')
        # 遍历所有 signal_date，买入价 = T 日 close
        for d in [d for d in k.index if start <= d <= end]:
            try:
                idx = cal_list.index(d)
            except ValueError:
                continue
            entry = float(k.at[d, 'close'])
            # T+1 ~ T+20 窗口模拟
            path_dates = [cal_list[i] for i in range(idx + 1, min(idx + 21, len(cal_list)))]
            path = [(dd, float(k.at[dd, 'close']), float(k.at[dd, 'low'])) for dd in path_dates if dd in k.index]
            if not path:
                continue
            # 止损触发：期间任一日 low <= entry * 0.92
            stop_price = entry * 0.92
            ret = None
            for _, _, lo in path:
                if lo <= stop_price:
                    ret = -8.0  # 简化：触发即按 -8% 出
                    break
            if ret is None:
                last_close = path[-1][1]
                ret = (last_close - entry) / entry * 100
            records.append({'date': d, 'symbol': sym, 'r_hedge': ret})
    return pd.DataFrame(records)


# ==================== 报告格式化 ====================

def _fmt_full(name: str, full_rows: dict) -> str:
    lines = [f'### {name}', '']
    lines.append('| 窗口 | n | WR | AVG | PL |')
    lines.append('|---|---|---|---|---|')
    for lbl, row in full_rows.items():
        if row['n'] == 0:
            lines.append(f'| {lbl} | 0 | - | - | - |')
        else:
            pl = row['pl'] if row['pl'] is not None else '-'
            lines.append(f'| {lbl} | {row["n"]} | {row["wr"]}% | {row["avg"]:+.2f}% | {pl} |')
    return '\n'.join(lines) + '\n'


def _fmt_stability(name: str, stab_rows: dict) -> str:
    lines = [f'### {name} — 2 周滑窗稳定性', '']
    lines.append('| 窗口 | 窗口数 | WR 中位 | **WR>50% 占比** | AVG 中位 | AVG>0 占比 | PL 中位 |')
    lines.append('|---|---|---|---|---|---|---|')
    for lbl, s in stab_rows.items():
        n = s.get('n_windows', 0)
        if n == 0:
            lines.append(f'| {lbl} | 0 | - | - | - | - | - |')
            continue
        lines.append(
            f'| {lbl} | {n} | {s["wr_median"]}% | **{s["wr_gt50_pct"]}%** | '
            f'{s["avg_median"]:+.2f}% | {s["avg_gt0_pct"]}% | {s["pl_median"]} |'
        )
    return '\n'.join(lines) + '\n'


# ==================== 主流程 ====================

def run():
    print('[1/5] 载入 scores...')
    df = _load_scores()
    print(f'  n={len(df)}, dates={df["date"].nunique()}, window={df["date"].min()}~{df["date"].max()}')

    report_sections = []
    detail_csv = {}

    # 短持深度 / 短持标准 / 中持深值 / 组合 / 抄底：有 r_3d/5/10
    strategies = [
        ('#1 短持深度 (RSI<26 & PB≤60)', short_deep_hits(df)),
        ('#2 短持标准 (26≤RSI<30 & PB≤60)', short_standard_hits(df)),
        ('#3 中持深值 (1≤PE<10 & 26≤RSI<35)', middle_value_hits(df)),
        ('组合 Top-3 每日填充 (深度→标准→中持深值)', combined_top3(df, limit=3)),
        ('抄底 B (T-1 cum20d<-15 & 大阳线 & PE<30)', dipbuy_hits(df)),
    ]
    for name, hits in strategies:
        print(f'[2-4] {name}  n={len(hits)}')
        full_rows = {
            'T+3': _stat_full(hits, 'r_3d'),
            'T+5': _stat_full(hits, 'r_5d'),
            'T+10': _stat_full(hits, 'r_10d'),
        }
        stab_rows = {
            'T+3': _stability_summary(_rolling_stats(hits, 'r_3d')),
            'T+5': _stability_summary(_rolling_stats(hits, 'r_5d')),
            'T+10': _stability_summary(_rolling_stats(hits, 'r_10d')),
        }
        report_sections.append(_fmt_full(name, full_rows))
        report_sections.append(_fmt_stability(name, stab_rows))
        detail_csv[name] = hits

    # 避险：T+20 + 止损
    print('[5/5] 避险：模拟白名单 3 只 T+20+止损...')
    hedge = hedge_hits()
    print(f'  避险样本 n={len(hedge)}')
    if not hedge.empty:
        # 每个白名单分别 + 整体
        for sym in HEDGE_WHITELIST + ['_合计']:
            sub = hedge if sym == '_合计' else hedge[hedge['symbol'] == sym]
            full = {'T+20': _stat_full(sub, 'r_hedge')}
            stab = {'T+20': _stability_summary(_rolling_stats(sub, 'r_hedge'))}
            report_sections.append(_fmt_full(f'避险 {sym}', full))
            report_sections.append(_fmt_stability(f'避险 {sym}', stab))
        detail_csv['避险'] = hedge

    # 输出
    out_md = Path('backtest_data/results/report/rolling_report.md')
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(
        f'# 滑动窗口回测报告\n\n'
        f'- 窗口定义：10 交易日（≈2 周），步长 5 日\n'
        f'- 数据范围：{df["date"].min()} ~ {df["date"].max()}（{df["date"].nunique()} 日）\n'
        f'- kline 口径：hfq（后复权）\n\n'
        + '\n'.join(report_sections),
        encoding='utf-8',
    )
    print(f'\n报告写入: {out_md}')

    for name, data in detail_csv.items():
        safe = name.split(' ')[0].replace('/', '_')
        p = Path(f'backtest_data/results/report/hits_{safe}.csv')
        data.to_csv(p, index=False)
    print(f'明细 CSV 写入 report/hits_*.csv')


if __name__ == '__main__':
    run()
