"""Dipbuy Scan Tool —— 7.3 抄底策略一键扫描。

策略对应 `a_share_strategy.md` 7.3：**全主板扫描，无候选池依赖**。

触发 3 条件（10:45 用昨日完整数据判定）：
1. 昨日 `cum_pct_20d < -15`  （月跌 >15%）
2. 昨日大阳线：`body_pct > 60` 且 `is_bullish = true`
3. 昨日 PE 3 年分位 < 30%

一票否决：今日实时判定（涨停、低价、流动性）—— 跟 strategy_scan 同口径

返回：`hits` list of {symbol, name, snapshot} + stats
"""
from __future__ import annotations

import glob
import time as _time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from ..base_tool import BaseTool
from ...market_data import MarketData
from ...market_data.valuation_data import ValuationDataService
from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
KLINE_DIR = _PROJECT_ROOT / "data" / "market_data" / "kline"


class DipbuyScanTool(BaseTool):
    """抄底策略一键扫描工具（7.3）。"""

    name = "dipbuy_scan"
    description = (
        "全主板扫描抄底命中（月跌>15% + 昨日大阳线 + PE 3年分位<30）。"
        "本地 kline + valuation 跑，<5 秒出结果。LLM 直接拿命中名单下单。"
    )

    tools = [
        (
            "scan",
            "一键扫全主板，返回满足 7.3 抄底 3 条件 + 一票否决的标的。",
            "scan",
            {
                "cum20d_threshold": {"type": "number", "description": "月跌阈值（<-15 表示月跌>15%）", "default": -15.0},
                "body_pct_threshold": {"type": "number", "description": "大阳线实体占比阈值", "default": 60.0},
                "pe_percentile_threshold": {"type": "number", "description": "PE 3 年分位阈值（<30 为低估）", "default": 30.0},
            },
            {
                "date": "扫描基准日期（今日）",
                "signal_date": "信号判定日期（昨日，T-1）",
                "hits": "命中标的 list of {symbol, name, snapshot: {cum_pct_20d, body_pct, pe_percentile_36m, close_yesterday}}",
                "vetoed": "被一票否决的候选 list of {symbol, name, reason}",
                "stats": "candidate_total / after_cum20d / after_body / after_pe / vetoed / hits / elapsed_sec",
            },
        ),
    ]

    def _initialize(self):
        self.market_data = MarketData()
        self.valuation_svc = ValuationDataService()

    # ---------------- 一票否决 ----------------

    @staticmethod
    def _check_veto(kdf: pd.DataFrame) -> Optional[str]:
        """今日实时判定：涨停、低价、低流动性、累涨过高。"""
        if len(kdf) < 21:
            return "kline 不足 21 日"
        today = kdf.iloc[-1]
        yesterday = kdf.iloc[-2]
        # 当日涨停
        try:
            prev_close = float(yesterday["close"])
            today_close = float(today["close"])
            if prev_close > 0:
                pct_today = (today_close - prev_close) / prev_close * 100
                if pct_today >= 9.8:
                    return f"当日已涨停 ({pct_today:.1f}%)"
        except Exception:
            pass
        # 股价 < 2 元
        try:
            if 0 < float(today["close"]) < 2:
                return f"股价过低 ({today['close']:.2f} < 2)"
        except Exception:
            pass
        # 近 5 日累涨 > 20
        try:
            c = kdf["close"].values
            cum5 = (c[-1] - c[-6]) / c[-6] * 100
            if cum5 > 20:
                return f"近 5 日累涨过高 ({cum5:.1f}% > 20%)"
        except Exception:
            pass
        # 低流动性（近 20 日日均成交额 < 1.2 亿）
        try:
            if "amount" in kdf.columns:
                avg_amount = kdf["amount"].iloc[-20:].mean() / 1e8
                if avg_amount < 1.2:
                    return f"低流动性 (日均成交 {avg_amount:.2f} 亿 < 1.2)"
        except Exception:
            pass
        return None

    # ---------------- 主入口 ----------------

    def scan(
        self,
        cum20d_threshold: float = -15.0,
        body_pct_threshold: float = 60.0,
        pe_percentile_threshold: float = 30.0,
    ) -> Dict[str, Any]:
        t0 = _time.time()
        # 读股票名字映射
        name_map: Dict[str, str] = {}
        stock_list_file = _PROJECT_ROOT / "data" / "market_data" / "stock_list.parquet"
        if stock_list_file.exists():
            try:
                sl = pd.read_parquet(stock_list_file)
                name_map = dict(zip(sl["symbol"].astype(str), sl["name"]))
            except Exception:
                pass

        # 遍历本地 kline
        kline_files = sorted(glob.glob(str(KLINE_DIR / "[0-9]*.parquet")))
        stats = {
            "candidate_total": 0, "after_cum20d": 0, "after_body": 0,
            "after_pe": 0, "vetoed": 0, "hits": 0,
        }
        hits: List[Dict[str, Any]] = []
        vetoed: List[Dict[str, Any]] = []
        today_date = None
        yesterday_date = None

        for kf in kline_files:
            sym = Path(kf).stem
            # 只扫沪深主板
            if not (sym.startswith("00") or sym.startswith("60")):
                continue
            stats["candidate_total"] += 1
            try:
                kdf = pd.read_parquet(
                    kf, columns=["trade_date", "open", "high", "low", "close", "amount"]
                ).sort_values("trade_date").reset_index(drop=True)
            except Exception:
                continue
            if len(kdf) < 22:
                continue
            if today_date is None:
                today_date = str(kdf.iloc[-1]["trade_date"])
                yesterday_date = str(kdf.iloc[-2]["trade_date"])

            # 条件 1: 昨日 cum_pct_20d < threshold
            closes = kdf["close"].values
            if len(closes) < 22:
                continue
            cum20d = (closes[-2] - closes[-22]) / closes[-22] * 100 if closes[-22] else 0
            if cum20d >= cum20d_threshold:
                continue
            stats["after_cum20d"] += 1

            # 条件 2: 昨日大阳线
            yrow = kdf.iloc[-2]
            o, h, l, c = yrow["open"], yrow["high"], yrow["low"], yrow["close"]
            if h == l:
                continue
            body_pct = abs(c - o) / (h - l) * 100
            is_bullish = c > o
            if not (body_pct > body_pct_threshold and is_bullish):
                continue
            stats["after_body"] += 1

            # 条件 3: PE 3 年分位 < threshold
            try:
                pe_result = self.valuation_svc.calculate_pe_percentile(sym, months=36)
                pe_pct = pe_result.get("percentile") if pe_result else None
            except Exception:
                pe_pct = None
            if pe_pct is None or pe_pct >= pe_percentile_threshold:
                continue
            stats["after_pe"] += 1

            # 一票否决
            veto_reason = self._check_veto(kdf)
            name = name_map.get(sym, "")
            if veto_reason:
                stats["vetoed"] += 1
                vetoed.append({"symbol": sym, "name": name, "reason": veto_reason})
                continue

            # 命中
            stats["hits"] += 1
            hits.append({
                "symbol": sym,
                "name": name,
                "snapshot": {
                    "signal_date": yesterday_date,
                    "cum_pct_20d": round(float(cum20d), 2),
                    "body_pct": round(float(body_pct), 1),
                    "pe_percentile_36m": round(float(pe_pct), 2),
                    "close_yesterday": round(float(c), 3),
                    "close_today": round(float(kdf.iloc[-1]["close"]), 3),
                },
            })

        # 按 PE 分位升序（最低估优先）
        hits.sort(key=lambda h: h["snapshot"]["pe_percentile_36m"])

        elapsed = _time.time() - t0
        stats["elapsed_sec"] = round(elapsed, 2)
        logger.info(
            f"[dipbuy_scan] {stats['candidate_total']} 主板股扫描: "
            f"月跌→{stats['after_cum20d']} 大阳→{stats['after_body']} "
            f"PE<30→{stats['after_pe']} 否决 {stats['vetoed']} 命中 {stats['hits']}，{elapsed:.1f}s"
        )
        return {
            "date": today_date or "",
            "signal_date": yesterday_date or "",
            "hits": hits,
            "vetoed": vetoed,
            "stats": stats,
        }
