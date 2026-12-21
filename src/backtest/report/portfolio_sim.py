"""组合回测：五档策略资金曲线模拟。

规则（用户 2026-12-21 确认）：
- 起始资金 10 万元；每次建仓 = 建仓时总资产 × 20%；最多同时 5 仓
- 买入价：signal_date D 开盘（和生产 T+1 撮合一致；scores 已用 D-1 数据算信号）
- 卖出价：#1/#2/#3 → T+5 开盘；#4 → T+2 开盘；#5 → T+1 开盘
- 止损：持仓期间任一日收盘跌幅 ≤ -8%（相对买入价），**次日开盘**平仓
- 手续费：买入佣金 0.03%；卖出佣金 0.03% + 印花税 0.05%（共 0.08%）
- A 股 100 股 round lot
- 同一标的若已在持仓中，跳过
- 五档命中按**生产填充顺序** #1 深度 → #4 T+2 → #5 T+1 → #2 标准 → #3 中持 扫
  （生产按 PL 降序 + 兑现速度排，深超卖档插在中间）
- 每档每天至多建一仓（因为单仓 20%，连续扫 5 档正好填满空位）

命中口径（严格对齐 strategy_scan_tool.py + rolling_report.py）：
- #1 短持深度：s_val≥1 & s_div≥1 & s_rsi≥1 & rsi14<26 & pb_pct≤60 & s_block≠1 & !veto，rsi14 升序
- #2 短持标准：s_val≥1 & s_div≥1 & s_rsi≥1 & 26≤rsi14<30 & pb_pct≤60 & s_block≠1 & !veto，pe_pct 升序
- #3 中持深值：1≤pe_pct<10 & s_div≥1 & s_rsi≥1 & 26≤rsi14<35 & !veto（不限 PB，不剔 s_block），pe_pct 升序
- #4 深超卖+累跌：rsi14≤25 & cum20≤-20 & body_pct>8 & vol_ratio_20d>1.5 & is_bullish=False
                   & pe_pct≤30 & s_block≠1 & !veto，cum20 升序
- #5 深超卖+主力：rsi14≤25 & cum20≤-15 & pe_pct≤30 & main_fund_cum5d>0 & s_block≠1 & !veto，
                   main_fund 降序

输出：
- 每日 equity curve（cash + 持仓市值）
- 每笔交易明细
- 汇总：总收益、年化、夏普、最大回撤、交易胜率

CLI:
    python -m src.backtest.report.portfolio_sim --start 20250101 --end 20261214
"""
from __future__ import annotations
import argparse
import glob
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

SCORES_DIR = Path('backtest_data/results/scores')
KLINE_DIR = Path('backtest_data/kline')
OUT_DIR = Path('backtest_data/results/portfolio_sim')
CHART_DIR = Path('docs/img')
BENCHMARK_CACHE = Path('backtest_data/benchmark_sh000300.parquet')
BENCHMARK_SYMBOL = 'sh000300'   # 沪深 300

# ========== 参数 ==========
INIT_CAPITAL = 100_000.0
POS_PCT = 0.20              # 每仓 20%
MAX_POSITIONS = 5
BUY_FEE = 0.0003            # 买入佣金 0.03%
SELL_FEE = 0.0008           # 卖出佣金 + 印花税 0.08%
STOP_LOSS = -0.08           # -8% 收盘止损
LOT_SIZE = 100              # A 股 100 股/手

# 各档持仓窗口（天）
HOLD_DAYS = {1: 5, 2: 5, 3: 5, 4: 2, 5: 1}

# 各档排序键：(字段, 升序?)
TIER_SORT = {
    1: ('rsi14', True),
    2: ('pe_percentile_36m', True),
    3: ('pe_percentile_36m', True),
    4: ('cum_pct_20d', True),
    5: ('main_fund_cum5d_yuan', False),
}

TIER_NAMES = {
    1: '#1 深度',
    2: '#2 标准',
    3: '#3 中持深值',
    4: '#4 深超卖T+2',
    5: '#5 深超卖T+1',
}


# ========== 命中筛选 ==========

def tier1_hits(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df['s_val'] >= 1) & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] < 26) & (df['pb_percentile_36m'] <= 60)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ]


def tier2_hits(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df['s_val'] >= 1) & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] >= 26) & (df['rsi14'] < 30) & (df['pb_percentile_36m'] <= 60)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ]


def tier3_hits(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df['pe_percentile_36m'] >= 1) & (df['pe_percentile_36m'] < 10)
        & (df['s_div'] >= 1) & (df['s_rsi'] >= 1)
        & (df['rsi14'] >= 26) & (df['rsi14'] < 35)
        & df['veto'].isna()
    ]


def tier4_hits(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df['rsi14'] <= 25)
        & (df['cum_pct_20d'] <= -20)
        & (df['body_pct'] > 8)
        & (df['vol_ratio_20d'] > 1.5)
        & (df['is_bullish'] == False)  # noqa: E712
        & (df['pe_percentile_36m'] <= 30)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ]


def tier5_hits(df: pd.DataFrame) -> pd.DataFrame:
    return df[
        (df['rsi14'] <= 25)
        & (df['cum_pct_20d'] <= -15)
        & (df['pe_percentile_36m'] <= 30)
        & (df['main_fund_cum5d_yuan'] > 0)
        & (df['s_block'] != 1)
        & df['veto'].isna()
    ]


TIER_FILTERS = {1: tier1_hits, 2: tier2_hits, 3: tier3_hits, 4: tier4_hits, 5: tier5_hits}

# 生产填充顺序（和 strategy_scan_tool.py::473 / a_share_strategy.md::344 对齐）：
# #1 深度 > #4 深超卖T+2 > #5 深超卖T+1 > #2 标准 > #3 中持深值（PL 降序 + 兑现速度）
PRIORITY_ORDER = [1, 4, 5, 2, 3]


# ========== 数据加载 ==========

_kline_cache: dict[str, pd.DataFrame] = {}


def load_kline(symbol: str) -> pd.DataFrame:
    if symbol in _kline_cache:
        return _kline_cache[symbol]
    p = KLINE_DIR / f'{symbol}.parquet'
    if not p.exists():
        _kline_cache[symbol] = pd.DataFrame()
        return _kline_cache[symbol]
    df = pd.read_parquet(p)
    df['trade_date'] = df['trade_date'].astype(str)
    df = df.set_index('trade_date', drop=False)
    _kline_cache[symbol] = df
    return df


def load_trade_cal() -> list[str]:
    files = sorted(glob.glob(str(SCORES_DIR / '*.parquet')))
    return [Path(f).stem for f in files]


def load_scores_range(start: str, end: str) -> dict[str, pd.DataFrame]:
    out = {}
    for f in sorted(glob.glob(str(SCORES_DIR / '*.parquet'))):
        d = Path(f).stem
        if start <= d <= end:
            df = pd.read_parquet(f)
            df['date'] = df['date'].astype(str)
            df['symbol'] = df['symbol'].astype(str).str.zfill(6)
            out[d] = df
    return out


# ========== 仓位 ==========

@dataclass
class Position:
    symbol: str
    name: str
    tier: int
    entry_date: str
    entry_open: float
    shares: int
    cost: float                  # 含买入手续费的总成本
    planned_exit_date: str       # 按 tier 窗口的到期日
    stop_loss_triggered_date: Optional[str] = None  # -8% 触发日（exit 在次日 open）
    # 用于止损判定
    stop_price: float = 0.0


# ========== 主模拟器 ==========

def simulate(start: str, end: str, verbose: bool = False) -> dict:
    cal = load_trade_cal()
    cal_set = set(cal)
    # 处理区间内的所有已知交易日
    sim_dates = [d for d in cal if start <= d <= end]
    if not sim_dates:
        raise RuntimeError(f'区间 {start}~{end} 无 scores 数据')

    scores_map = load_scores_range(start, end)

    cash = INIT_CAPITAL
    positions: list[Position] = []
    equity_rows = []
    trades = []

    def date_add_trading(d: str, n: int) -> Optional[str]:
        """返回 d 之后第 n 个交易日（在 cal 内）；越界返回 None。"""
        try:
            idx = cal.index(d)
        except ValueError:
            return None
        tgt = idx + n
        if tgt >= len(cal):
            return None
        return cal[tgt]

    def _safe_px(px, fallback: float) -> float:
        try:
            v = float(px)
        except (TypeError, ValueError):
            return fallback
        return v if np.isfinite(v) else fallback

    def portfolio_mv_close(today: str) -> float:
        """用 today 收盘价估值，用于日终 equity 曲线。"""
        mv = 0.0
        for p in positions:
            kl = load_kline(p.symbol)
            if today in kl.index:
                px = _safe_px(kl.at[today, 'close'], p.entry_open)
            else:
                px = p.entry_open
            mv += p.shares * px
        return mv

    def portfolio_mv_open(today: str) -> float:
        """用 today 开盘价估值，用于当日 open 建仓时的 20% 预算核算（无 lookahead）。"""
        mv = 0.0
        for p in positions:
            kl = load_kline(p.symbol)
            if today in kl.index:
                px = _safe_px(kl.at[today, 'open'], p.entry_open)
            else:
                px = p.entry_open
            mv += p.shares * px
        return mv

    for i, D in enumerate(sim_dates):
        # ---------- 1. 先处理退出：到期 or 止损触发 ----------
        remain: list[Position] = []
        for p in positions:
            exit_today = False
            reason = ''

            if p.stop_loss_triggered_date is not None:
                # 前一日收盘触发了止损 → 今日 open 卖
                exit_today = True
                reason = 'stop_loss'
            elif D >= p.planned_exit_date:
                exit_today = True
                reason = 'maturity'

            if exit_today:
                kl = load_kline(p.symbol)
                if D not in kl.index:
                    # 今日停牌：顺延到下一个有数据的交易日
                    # 为保守，把 planned_exit_date 顺延
                    next_d = date_add_trading(D, 1)
                    if next_d is None:
                        remain.append(p)
                        continue
                    p.planned_exit_date = next_d
                    remain.append(p)
                    continue
                sell_open_raw = kl.at[D, 'open']
                try:
                    sell_open = float(sell_open_raw)
                except (TypeError, ValueError):
                    sell_open = float('nan')
                if not np.isfinite(sell_open) or sell_open <= 0:
                    # open 异常：顺延一天
                    next_d = date_add_trading(D, 1)
                    if next_d is None:
                        remain.append(p)
                        continue
                    p.planned_exit_date = next_d
                    remain.append(p)
                    continue
                proceeds = p.shares * sell_open * (1 - SELL_FEE)
                cash += proceeds
                pnl = proceeds - p.cost
                pnl_pct = pnl / p.cost * 100 if p.cost else 0
                hold_days = (sim_dates.index(D) - sim_dates.index(p.entry_date)
                             if p.entry_date in sim_dates else None)
                trades.append({
                    'symbol': p.symbol, 'name': p.name, 'tier': p.tier,
                    'entry_date': p.entry_date, 'exit_date': D,
                    'entry_open': p.entry_open, 'exit_open': sell_open,
                    'shares': p.shares, 'cost': round(p.cost, 2),
                    'proceeds': round(proceeds, 2),
                    'pnl': round(pnl, 2), 'pnl_pct': round(pnl_pct, 2),
                    'hold_days': hold_days, 'exit_reason': reason,
                })
                if verbose:
                    print(f'  [{D}] SELL {p.symbol} {p.name} tier{p.tier} '
                          f'@{sell_open:.2f} pnl={pnl:.0f}({pnl_pct:+.2f}%) reason={reason}')
            else:
                remain.append(p)
        positions = remain

        # ---------- 2. 建仓（扫 scores[D]，按 #1→#5 优先级补足 5 仓）----------
        df = scores_map.get(D)
        if df is not None:
            held_syms = {p.symbol for p in positions}
            for tier in PRIORITY_ORDER:
                if len(positions) >= MAX_POSITIONS:
                    break
                hits = TIER_FILTERS[tier](df).copy()
                if hits.empty:
                    continue
                hits = hits[~hits['symbol'].isin(held_syms)]
                if hits.empty:
                    continue
                sort_col, asc = TIER_SORT[tier]
                hits = hits.sort_values(sort_col, ascending=asc, na_position='last')
                # 可能第一只因 open 缺失/停牌 skip，顺位挑下一只
                for _, row in hits.iterrows():
                    if len(positions) >= MAX_POSITIONS:
                        break
                    sym = row['symbol']
                    if sym in held_syms:
                        continue
                    kl = load_kline(sym)
                    if D not in kl.index:
                        continue
                    try:
                        buy_open = float(kl.at[D, 'open'])
                    except (TypeError, ValueError):
                        continue
                    if not np.isfinite(buy_open) or buy_open <= 0:
                        continue
                    # 仓位目标现金：建仓时总资产 × 20%（持仓按 D open 估值，无 lookahead）
                    total = cash + portfolio_mv_open(D)
                    target_cash = total * POS_PCT
                    if cash < target_cash * 0.5:
                        # 现金不足一半仓位：放弃该档本次
                        break
                    use_cash = min(cash, target_cash)
                    gross_shares = use_cash / (buy_open * (1 + BUY_FEE))
                    shares = int(gross_shares // LOT_SIZE) * LOT_SIZE
                    if shares < LOT_SIZE:
                        continue
                    cost = shares * buy_open * (1 + BUY_FEE)
                    if cost > cash:
                        continue
                    cash -= cost
                    exit_d = date_add_trading(D, HOLD_DAYS[tier])
                    if exit_d is None:
                        # 行情窗口尾部越界：直接跳过
                        cash += cost
                        continue
                    stop_price = buy_open * (1 + STOP_LOSS)
                    nm_raw = row.get('name')
                    nm = '' if nm_raw is None or (isinstance(nm_raw, float) and pd.isna(nm_raw)) else str(nm_raw)
                    p = Position(
                        symbol=sym, name=nm,
                        tier=tier, entry_date=D, entry_open=buy_open,
                        shares=shares, cost=cost,
                        planned_exit_date=exit_d,
                        stop_price=stop_price,
                    )
                    positions.append(p)
                    held_syms.add(sym)
                    if verbose:
                        print(f'  [{D}] BUY  {sym} {p.name} tier{tier} '
                              f'@{buy_open:.2f} shares={shares} cost={cost:.0f} exit={exit_d}')
                    break  # 该档只开一仓

        # ---------- 3. 当日收盘后判定止损（下一个交易日 open 平）----------
        next_d = date_add_trading(D, 1)
        for p in positions:
            if p.stop_loss_triggered_date is not None:
                continue
            kl = load_kline(p.symbol)
            if D not in kl.index:
                continue
            try:
                close_D = float(kl.at[D, 'close'])
            except (TypeError, ValueError):
                continue
            if not np.isfinite(close_D):
                continue
            if close_D <= p.stop_price and next_d is not None:
                p.stop_loss_triggered_date = D
                # 把 planned_exit_date 提前为 next_d，确保下一轮直接 exit
                if next_d < p.planned_exit_date:
                    p.planned_exit_date = next_d

        # ---------- 4. 记录当日 equity ----------
        mv = portfolio_mv_close(D)
        equity_rows.append({
            'date': D,
            'cash': round(cash, 2),
            'mv': round(mv, 2),
            'total': round(cash + mv, 2),
            'positions': len(positions),
        })

    # ---------- 收尾：区间末强平所有持仓（按最后交易日 close 估值）----------
    last_D = sim_dates[-1]
    for p in list(positions):
        kl = load_kline(p.symbol)
        if last_D in kl.index:
            try:
                last_close = float(kl.at[last_D, 'close'])
            except (TypeError, ValueError):
                last_close = p.entry_open
            if not np.isfinite(last_close) or last_close <= 0:
                last_close = p.entry_open
            proceeds = p.shares * last_close * (1 - SELL_FEE)
            cash += proceeds
            trades.append({
                'symbol': p.symbol, 'name': p.name, 'tier': p.tier,
                'entry_date': p.entry_date, 'exit_date': last_D,
                'entry_open': p.entry_open, 'exit_open': last_close,
                'shares': p.shares, 'cost': round(p.cost, 2),
                'proceeds': round(proceeds, 2),
                'pnl': round(proceeds - p.cost, 2),
                'pnl_pct': round((proceeds - p.cost) / p.cost * 100, 2),
                'hold_days': None, 'exit_reason': 'period_end',
            })
    positions = []

    equity_df = pd.DataFrame(equity_rows)
    trades_df = pd.DataFrame(trades)

    # 汇总
    stats = summarize(equity_df, trades_df)

    return {'equity': equity_df, 'trades': trades_df, 'stats': stats}


# ========== 汇总指标 ==========

def summarize(equity: pd.DataFrame, trades: pd.DataFrame) -> dict:
    if equity.empty:
        return {}
    total_start = INIT_CAPITAL
    total_end = float(equity['total'].iloc[-1])
    ret_pct = (total_end / total_start - 1) * 100
    days = len(equity)
    years = days / 252
    annual_ret_pct = ((total_end / total_start) ** (1 / years) - 1) * 100 if years > 0 else 0

    # 日收益率序列
    equity_sorted = equity.sort_values('date').reset_index(drop=True)
    daily_ret = equity_sorted['total'].pct_change().dropna()
    sharpe = (daily_ret.mean() / daily_ret.std() * np.sqrt(252)) if daily_ret.std() > 0 else 0

    # 最大回撤
    cummax = equity_sorted['total'].cummax()
    dd = (equity_sorted['total'] / cummax - 1)
    max_dd_pct = float(dd.min()) * 100

    # 交易层面
    n_trades = len(trades)
    if n_trades > 0:
        wr = (trades['pnl'] > 0).mean() * 100
        avg_pnl_pct = trades['pnl_pct'].mean()
        by_tier = trades.groupby('tier').agg(
            n=('pnl', 'count'),
            wr=('pnl', lambda s: (s > 0).mean() * 100),
            avg_pct=('pnl_pct', 'mean'),
        ).round(2).to_dict('index')
    else:
        wr = 0
        avg_pnl_pct = 0
        by_tier = {}

    return {
        'init_capital': total_start,
        'final_equity': round(total_end, 2),
        'total_return_pct': round(ret_pct, 2),
        'annual_return_pct': round(annual_ret_pct, 2),
        'sharpe': round(sharpe, 2),
        'max_drawdown_pct': round(max_dd_pct, 2),
        'trading_days': days,
        'n_trades': n_trades,
        'win_rate_pct': round(wr, 2),
        'avg_trade_pnl_pct': round(avg_pnl_pct, 2),
        'by_tier': by_tier,
    }


# ========== 基准（沪深 300）==========

def load_benchmark(start: str, end: str) -> pd.DataFrame:
    """加载沪深 300 日线，带本地缓存。返回 columns=[date, close]。"""
    df = None
    if BENCHMARK_CACHE.exists():
        df = pd.read_parquet(BENCHMARK_CACHE)
        df['date'] = df['date'].astype(str)
        if df['date'].max() >= end and df['date'].min() <= start:
            return df[(df['date'] >= start) & (df['date'] <= end)].copy()
    # 缓存缺或过旧 → 从 akshare 拉取
    try:
        import akshare as ak
        raw = ak.stock_zh_index_daily(symbol=BENCHMARK_SYMBOL)
        raw['date'] = pd.to_datetime(raw['date']).dt.strftime('%Y%m%d')
        raw = raw[['date', 'close']].copy()
        BENCHMARK_CACHE.parent.mkdir(parents=True, exist_ok=True)
        raw.to_parquet(BENCHMARK_CACHE)
        return raw[(raw['date'] >= start) & (raw['date'] <= end)].copy()
    except Exception as e:
        print(f'  [warn] 基准拉取失败：{e}；跳过基准叠加')
        return pd.DataFrame(columns=['date', 'close'])


# ========== 绘图 ==========

def plot_equity(equity: pd.DataFrame, trades: pd.DataFrame, stats: dict, out_path: Path, title: str = None):
    """绘制资金曲线 + 回撤 双 pane。"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    if equity.empty:
        return
    eq = equity.sort_values('date').reset_index(drop=True)
    eq['dt'] = pd.to_datetime(eq['date'], format='%Y%m%d')
    eq['cummax'] = eq['total'].cummax()
    eq['dd_pct'] = (eq['total'] / eq['cummax'] - 1) * 100

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(12, 7), sharex=True,
        gridspec_kw={'height_ratios': [3, 1], 'hspace': 0.08},
    )

    # 顶部：资金曲线
    ax1.plot(eq['dt'], eq['total'], color='#1f77b4', linewidth=1.6, label='策略总资金', zorder=3)
    ax1.axhline(INIT_CAPITAL, color='gray', linestyle='--', linewidth=0.8, alpha=0.6, label=f'起始资金 ¥{INIT_CAPITAL:,.0f}')
    ax1.fill_between(eq['dt'], INIT_CAPITAL, eq['total'],
                      where=(eq['total'] >= INIT_CAPITAL), color='#2ca02c', alpha=0.08)
    ax1.fill_between(eq['dt'], INIT_CAPITAL, eq['total'],
                      where=(eq['total'] < INIT_CAPITAL), color='#d62728', alpha=0.08)

    # 叠加沪深 300（归一化到起始资金）
    bench_ret_pct = None
    bm = load_benchmark(eq['date'].iloc[0], eq['date'].iloc[-1])
    if not bm.empty:
        bm = bm.sort_values('date').reset_index(drop=True)
        base_close = float(bm['close'].iloc[0])
        bm['dt'] = pd.to_datetime(bm['date'], format='%Y%m%d')
        bm['value'] = INIT_CAPITAL * bm['close'] / base_close
        ax1.plot(bm['dt'], bm['value'], color='#ff7f0e', linewidth=1.2,
                 linestyle='-', alpha=0.85, label='沪深 300（基准）', zorder=2)
        bench_end = float(bm['value'].iloc[-1])
        bench_ret_pct = (bench_end / INIT_CAPITAL - 1) * 100
    ax1.set_ylabel('资金 (¥)', fontsize=11)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x/1000:.0f}K'))
    ax1.grid(True, alpha=0.3)
    ax1.legend(loc='upper left', fontsize=9)

    ttl = title or f"五档组合策略 · {eq['date'].iloc[0]} → {eq['date'].iloc[-1]}"
    alpha_str = ''
    if bench_ret_pct is not None:
        alpha = stats['total_return_pct'] - bench_ret_pct
        alpha_str = f" · 沪深300 {bench_ret_pct:+.2f}% · 超额 {alpha:+.2f}%"
    subtitle = (
        f"总收益 {stats['total_return_pct']:+.2f}% · "
        f"年化 {stats['annual_return_pct']:+.2f}% · "
        f"夏普 {stats['sharpe']:.2f} · "
        f"回撤 {stats['max_drawdown_pct']:.2f}% · "
        f"胜率 {stats['win_rate_pct']:.1f}% ({stats['n_trades']} 笔)"
        f"{alpha_str}"
    )
    ax1.set_title(f'{ttl}\n{subtitle}', fontsize=12, pad=12)

    # 底部：回撤
    ax2.fill_between(eq['dt'], 0, eq['dd_pct'], color='#d62728', alpha=0.4)
    ax2.plot(eq['dt'], eq['dd_pct'], color='#d62728', linewidth=0.8)
    ax2.set_ylabel('回撤 (%)', fontsize=10)
    ax2.set_xlabel('日期', fontsize=10)
    ax2.grid(True, alpha=0.3)
    ax2.axhline(0, color='black', linewidth=0.5)

    # 中文字体兜底：macOS/Linux 都有的 serif 字体即可
    plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Heiti SC', 'Hiragino Sans GB',
                                       'WenQuanYi Zen Hei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120, bbox_inches='tight')
    plt.close(fig)


# ========== 每日操作数折线图 ==========

def plot_daily_ops(trades: pd.DataFrame, equity: pd.DataFrame, out_path: Path):
    """每日买入/卖出次数折线图（含 7 日移动平均）。"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    if trades.empty or equity.empty:
        return

    dates = pd.to_datetime(equity['date'].astype(str).sort_values(), format='%Y%m%d').reset_index(drop=True)
    dt_index = pd.DatetimeIndex(dates)

    buys = trades['entry_date'].astype(str).value_counts().sort_index()
    sells = trades['exit_date'].astype(str).value_counts().sort_index()

    def _to_daily(series):
        s = pd.Series(series.values, index=pd.to_datetime(series.index, format='%Y%m%d'))
        return s.reindex(dt_index, fill_value=0)

    buy_s = _to_daily(buys)
    sell_s = _to_daily(sells)
    total_s = buy_s + sell_s
    ma7 = total_s.rolling(7, min_periods=1).mean()

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(dt_index, buy_s.values, color='#2ca02c', linewidth=0.9, alpha=0.6, label='买入')
    ax.plot(dt_index, sell_s.values, color='#d62728', linewidth=0.9, alpha=0.6, label='卖出')
    ax.plot(dt_index, ma7.values, color='#1f77b4', linewidth=1.6, label='总操作 7 日均线')
    ax.set_ylabel('每日操作数', fontsize=11)
    ax.set_xlabel('日期', fontsize=10)
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper left', fontsize=9)
    ax.set_title(f'每日操作数折线（{equity["date"].iloc[0]} → {equity["date"].iloc[-1]}，共 {len(trades)} 笔往返）',
                 fontsize=12, pad=10)

    plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Heiti SC', 'Hiragino Sans GB',
                                       'WenQuanYi Zen Hei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=120, bbox_inches='tight')
    plt.close(fig)


# ========== CLI ==========

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', default='20250101')
    ap.add_argument('--end', default='20261214')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--out-prefix', default='run')
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f'=== Portfolio Simulation {args.start} → {args.end} ===')
    result = simulate(args.start, args.end, verbose=args.verbose)

    equity_path = OUT_DIR / f'{args.out_prefix}_equity.csv'
    trades_path = OUT_DIR / f'{args.out_prefix}_trades.csv'
    result['equity'].to_csv(equity_path, index=False)
    result['trades'].to_csv(trades_path, index=False)

    stats = result['stats']
    print()
    print(f"初始资金:        {stats['init_capital']:>12,.0f}")
    print(f"期末权益:        {stats['final_equity']:>12,.0f}")
    print(f"总收益:          {stats['total_return_pct']:>11.2f}%")
    print(f"年化收益:        {stats['annual_return_pct']:>11.2f}%")
    print(f"夏普:            {stats['sharpe']:>12.2f}")
    print(f"最大回撤:        {stats['max_drawdown_pct']:>11.2f}%")
    print(f"交易日数:        {stats['trading_days']:>12}")
    print(f"交易笔数:        {stats['n_trades']:>12}")
    print(f"交易胜率:        {stats['win_rate_pct']:>11.2f}%")
    print(f"平均单笔收益:    {stats['avg_trade_pnl_pct']:>11.2f}%")
    print()
    print('分档表现:')
    for tier, row in stats.get('by_tier', {}).items():
        print(f"  {TIER_NAMES.get(tier, tier)}: n={row['n']:<5} WR={row['wr']:>5.1f}% "
              f"avg={row['avg_pct']:+.2f}%")
    print()
    print(f'equity 曲线 → {equity_path}')
    print(f'交易明细 → {trades_path}')

    chart_path = CHART_DIR / 'portfolio_equity.png'
    plot_equity(result['equity'], result['trades'], stats, chart_path)
    print(f'资金曲线图 → {chart_path}')

    ops_path = CHART_DIR / 'portfolio_daily_ops.png'
    plot_daily_ops(result['trades'], result['equity'], ops_path)
    print(f'每日操作数图 → {ops_path}')


if __name__ == '__main__':
    main()
