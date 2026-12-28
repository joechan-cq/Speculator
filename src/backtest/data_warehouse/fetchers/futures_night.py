"""商品期货夜盘数据。

新浪接口：
- 60 分钟线 `futures_zh_minute_sina`：每个合约只返回最近约 1000 根，已到期合约返回交割前的 1000 根
- 日线 `futures_zh_daily_sina`：连续合约（品种代码 + 0）全历史，日线把夜盘并入下一交易日

连续合约（如 CU0）换月时价格会跳空，且新浪 60 分钟线有周末脏 K 线，直接用会产生大量假夜盘波动。
所以夜盘按**具体合约**抓取，每个交易日取前一交易日收盘时持仓量最大的合约作为主力，
夜盘涨跌始终在同一合约内计算。

落地：
- backtest_data/futures/hourly/{SYM}/{CONTRACT}.parquet：具体合约 60 分钟线
- backtest_data/futures/daily/{SYM}.parquet：连续合约日线（含换月跳空）
- backtest_data/futures/night_returns.parquet：每品种每交易日一行
"""
from __future__ import annotations

import pandas as pd

from src.monitor.logger import agent_logger as logger

from ..config import WAREHOUSE_ROOT
from ..rate_limiter import rate_limited
from ..storage import write_parquet

DIR_FUTURES = WAREHOUSE_ROOT / "futures"
DIR_HOURLY = DIR_FUTURES / "hourly"
DIR_DAILY = DIR_FUTURES / "daily"
NIGHT_RETURNS = DIR_FUTURES / "night_returns.parquet"

MAIN_HOLD_MIN = 0.8

# 候选合约月份：覆盖 2026-04 ~ 2026-12 期间可能成为主力的合约
_M159 = ["2605", "2609", "2701", "2705"]
_MRB = ["2605", "2610", "2701", "2705"]
_MONTHLY = ["2607", "2608", "2609", "2610", "2611", "2612", "2701", "2702", "2703"]
_MPREC = ["2608", "2610", "2612", "2702", "2704", "2706"]

# 品种 → (中文名, 候选合约月份)
VARIETIES = {
    # 上期所 / 上期能源
    "CU": ("铜", _MONTHLY), "AL": ("铝", _MONTHLY), "ZN": ("锌", _MONTHLY), "PB": ("铅", _MONTHLY),
    "NI": ("镍", _MONTHLY), "SN": ("锡", _MONTHLY), "AO": ("氧化铝", _MONTHLY), "SS": ("不锈钢", _MONTHLY),
    "BC": ("国际铜", _MONTHLY), "SC": ("原油", _MONTHLY), "BU": ("沥青", _MONTHLY),
    "AU": ("黄金", _MPREC), "AG": ("白银", _MPREC),
    "RB": ("螺纹钢", _MRB), "HC": ("热卷", _MRB),
    "FU": ("燃料油", _M159), "RU": ("橡胶", _M159), "SP": ("纸浆", _M159), "BR": ("丁二烯橡胶", _M159),
    "LU": ("低硫燃料油", _M159), "NR": ("20号胶", _M159),
    # 大商所
    "I": ("铁矿石", _M159), "J": ("焦炭", _M159), "JM": ("焦煤", _M159), "A": ("豆一", _M159),
    "B": ("豆二", _M159), "M": ("豆粕", _M159), "Y": ("豆油", _M159), "P": ("棕榈油", _M159),
    "C": ("玉米", _M159), "CS": ("玉米淀粉", _M159), "L": ("塑料", _M159), "V": ("PVC", _M159),
    "PP": ("聚丙烯", _M159), "EG": ("乙二醇", _M159), "EB": ("苯乙烯", _M159), "PG": ("液化气", _MONTHLY),
    "RR": ("粳米", _M159),
    # 郑商所
    "TA": ("PTA", _M159), "MA": ("甲醇", _M159), "SR": ("白糖", _M159), "CF": ("棉花", _M159),
    "RM": ("菜粕", _M159), "OI": ("菜油", _M159), "FG": ("玻璃", _M159), "SA": ("纯碱", _M159),
    "PX": ("对二甲苯", _M159), "SH": ("烧碱", _M159), "PF": ("短纤", _M159), "CY": ("棉纱", _M159),
    "PR": ("瓶片", _M159),
}


@rate_limited("sina", max_retries=2)
def _fetch_hourly(contract: str) -> pd.DataFrame:
    import akshare as ak
    return ak.futures_zh_minute_sina(symbol=contract, period="60")


@rate_limited("sina", max_retries=2)
def _fetch_daily(sina_symbol: str) -> pd.DataFrame:
    import akshare as ak
    return ak.futures_zh_daily_sina(symbol=sina_symbol)


def _clean(hourly: pd.DataFrame) -> pd.DataFrame:
    """标注夜盘/白盘，丢掉周末白盘时段的脏 K 线。"""
    h = hourly.copy()
    h["datetime"] = pd.to_datetime(h["datetime"])
    hm = h["datetime"].dt.hour * 100 + h["datetime"].dt.minute
    h["night"] = (hm >= 2100) | (hm <= 300)
    weekend = h["datetime"].dt.weekday >= 5
    h = h[h["night"] | ~weekend]
    return h.sort_values("datetime").reset_index(drop=True)


def _sessions(h: pd.DataFrame) -> pd.DataFrame:
    """把一个合约的 K 线切成"夜盘 + 次日白盘"，一个白盘交易日一行。

    白盘 K 线归属自己的日期；夜盘 K 线归属它之后的第一个白盘日期。
    """
    h = h.copy()
    h["trade_date"] = h["datetime"].dt.strftime("%Y%m%d").where(~h["night"])
    h["trade_date"] = h["trade_date"].bfill()
    h = h.dropna(subset=["trade_date"])
    rows = []
    for td, g in h.groupby("trade_date"):
        n, d = g[g["night"]], g[~g["night"]]
        if d.empty:
            continue
        rows.append({
            "trade_date": td,
            "night_open": float(n["open"].iat[0]) if len(n) else None,
            "night_high": float(n["high"].max()) if len(n) else None,
            "night_low": float(n["low"].min()) if len(n) else None,
            "night_close": float(n["close"].iat[-1]) if len(n) else None,
            "day_open": float(d["open"].iat[0]),
            "day_close": float(d["close"].iat[-1]),
            "day_hold": float(d["hold"].iat[-1]),
        })
    return pd.DataFrame(rows)


def build_night_returns(sym: str, contracts: dict[str, pd.DataFrame],
                        daily: pd.DataFrame | None = None) -> pd.DataFrame:
    """按前一交易日收盘持仓量选主力合约，夜盘涨跌在同一合约内计算。

    daily 为连续合约日线：其持仓量即真实主力的持仓量。候选合约里持仓最大的
    不一定是真主力（如早期只有远月候选），所以只保留选中合约持仓 ≥ 主力 MAIN_HOLD_MIN 的日子。
    """
    per = []
    for code, raw in contracts.items():
        s = _sessions(_clean(raw))
        if s.empty:
            continue
        s = s.sort_values("trade_date").reset_index(drop=True)
        s["contract"] = code
        s["prev_close"] = s["day_close"].shift(1)
        s["prev_hold"] = s["day_hold"].shift(1)
        per.append(s)
    if not per:
        return pd.DataFrame()
    allc = pd.concat(per, ignore_index=True).dropna(subset=["prev_close", "prev_hold"])
    main = allc.loc[allc.groupby("trade_date")["prev_hold"].idxmax()].copy()
    main = main[main["night_close"].notna()]
    if daily is not None and not daily.empty:
        dh = daily.assign(d=pd.to_datetime(daily["date"]).dt.strftime("%Y%m%d")).set_index("d")["hold"]
        prev_main_hold = dh.shift(1).reindex(main["trade_date"]).values
        main = main[main["prev_hold"].values >= MAIN_HOLD_MIN * prev_main_hold]
    main["symbol"] = sym
    main["name"] = VARIETIES[sym][0]
    main["night_ret"] = main["night_close"] / main["prev_close"] - 1
    main["pre_open_ret"] = main["day_open"] / main["prev_close"] - 1
    cols = ["symbol", "name", "trade_date", "contract", "prev_close", "night_open", "night_high",
            "night_low", "night_close", "night_ret", "day_open", "pre_open_ret", "day_close"]
    return main[cols].sort_values("trade_date").reset_index(drop=True)


def fetch_and_save(refresh: bool = False) -> pd.DataFrame:
    frames, missing = [], []
    for sym, (name, months) in VARIETIES.items():
        contracts = {}
        for m in months:
            code = f"{sym}{m}"
            p = DIR_HOURLY / sym / f"{code}.parquet"
            if p.exists() and not refresh:
                contracts[code] = pd.read_parquet(p)
                continue
            try:
                df = _fetch_hourly(code)
            except Exception as e:
                logger.warning(f"[futures_night] {code} 失败：{e}")
                missing.append(code)
                continue
            if df is None or df.empty:
                missing.append(code)
                continue
            write_parquet(df, p)
            contracts[code] = df

        dp = DIR_DAILY / f"{sym}.parquet"
        if not dp.exists() or refresh:
            try:
                write_parquet(_fetch_daily(f"{sym}0"), dp)
            except Exception as e:
                logger.warning(f"[futures_night] {sym}0 日线失败：{e}")
        daily = pd.read_parquet(dp) if dp.exists() else None

        nr = build_night_returns(sym, contracts, daily)
        if nr.empty:
            logger.warning(f"[futures_night] {sym} {name} 无可用夜盘")
            continue
        frames.append(nr)
        logger.info(f"[futures_night] {sym} {name}：{len(contracts)} 个合约，夜盘 {len(nr)} 个，"
                    f"{nr['trade_date'].min()}~{nr['trade_date'].max()}，"
                    f"主力 {' → '.join(nr['contract'].drop_duplicates())}")

    out = pd.concat(frames, ignore_index=True)
    write_parquet(out, NIGHT_RETURNS)
    logger.info(f"[futures_night] 已写入 {NIGHT_RETURNS}：{out['symbol'].nunique()} 个品种，{len(out)} 行；"
                f"缺失合约 {len(missing)} 个：{', '.join(missing)}")
    return out
