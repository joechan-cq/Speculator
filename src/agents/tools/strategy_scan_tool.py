"""Strategy Scan Tool
策略扫描工具 — **脚本内直接返回钻石/短持命中标的**，无需 LLM 对每只候选逐一判定。

内部编排：
    candidate_pool_get → 65 候选
    → 对每只：读本地 kline + 本地 valuation
                → 算 7 个信号（s_lhb/s_val/s_macd/s_rsi/s_div/s_pat/s_tov）
                → 查一票否决（低流动性/亏损/涨停/5日累涨>20/换手率>20/ST）
                → 按 7.1 入场规则分类
    → 返回 {diamond_hits, short_hits, vetoed, no_signal}

LLM 收到的直接是命中标的 + 必要字段，省掉 60-80% token。

策略对应 `src/agents/trading_agent/skills/a_share_strategy.md` 7.1：
- 钻石：s_lhb & s_val & s_macd & s_rsi (T+5-T+10 窗口)
- 短持：s_val & s_div & s_rsi (T+3-T+5 窗口)
- 同时命中按钻石
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from ..base_tool import BaseTool
from .candidate_pool_tool import CandidatePoolTool
from .market_data_tool import _compute_kline_stats, _compute_amount_stats
from ...market_data import MarketData
from ...market_data.valuation_data import ValuationDataService
from src.monitor.logger import agent_logger as logger


class StrategyScanTool(BaseTool):
    """
    策略扫描工具（一键选股）

    子工具：
    - scan: 跑完 7.1 全流程，返回命中标的
    """

    name = "strategy_scan"
    description = (
        "脚本内直接执行 7.1 入场规则（钻石+短持），返回已命中的标的和必要字段。"
        "省掉 LLM 对每只候选逐一调工具 + 判定的 token 消耗。"
    )

    tools = [
        (
            "scan",
            "一键扫描：候选池 + 信号判定 + 一票否决 + 分类命中。LLM 直接看结果下单。",
            "scan",
            {
                "institutional_n": {"type": "integer", "description": "龙虎榜 top", "default": 50},
                "repurchase_n": {"type": "integer", "description": "回购 top", "default": 30},
                "lxxd_n": {"type": "integer", "description": "连跌 top", "default": 40},
                "lookback_days": {"type": "integer", "description": "龙虎榜回溯天数", "default": 10},
            },
            {
                "date": "扫描基准日期",
                "short_hits_deep": "⭐ 优先级 #1：短持深度（RSI14<26 & PB≤60，按 RSI 升序）",
                "short_hits_standard": "⭐ 优先级 #2：短持标准（26≤RSI14<30 & PB≤60，按 PE 分位升序，最低估优先）",
                "diamond_hits": "⭐ 优先级 #3：钻石（lhb+val+macd+rsi 四信号共振，按信号总和降序）",
                "short_hits": "短持全集（RSI14<40，仅供调试参考，入场不要用）",
                "vetoed": "被一票否决的候选：list of {symbol, name, reason}",
                "no_signal": "候选池里既不命中钻石也不命中短持的 symbol 列表",
                "stats": "本次扫描统计：candidate_total/diamond/short_deep/short_standard/short/vetoed/no_signal/elapsed_sec",
            },
        ),
    ]

    def _initialize(self):
        self.candidate_tool = CandidatePoolTool()
        self.market_data = MarketData()
        self.valuation_svc = ValuationDataService()

    # ---------------- 一票否决（返回 reason 字符串 or None）----------------

    def _check_veto(
        self,
        symbol: str,
        name: str,
        kline_data: List[Dict[str, Any]],
        kline_stats: Dict[str, Any],
        amount_stats: Dict[str, Any],
    ) -> Optional[str]:
        """检查一票否决，返回拒绝理由 or None。"""
        # ST
        if "ST" in name.upper():
            return "ST 股"
        # 当日已涨停
        latest_candle = kline_stats.get("latest_candle") or {}
        pct_change_today = None
        if kline_data:
            pct_change_today = kline_data[-1].get("pct_change")
            if pct_change_today is None:
                # 从前后收盘价推
                if len(kline_data) >= 2:
                    try:
                        prev_close = float(kline_data[-2].get("close") or 0)
                        today_close = float(kline_data[-1].get("close") or 0)
                        if prev_close > 0:
                            pct_change_today = (today_close - prev_close) / prev_close * 100
                    except Exception:
                        pass
        if pct_change_today is not None and pct_change_today >= 9.8:
            return f"当日已涨停 ({pct_change_today:.1f}%)"
        # 股价 < 2 元
        try:
            last_close = float(kline_data[-1].get("close") or 0) if kline_data else 0
            if 0 < last_close < 2:
                return f"股价过低 ({last_close:.2f} < 2)"
        except Exception:
            pass
        # 近 5 日累计涨幅 > 20%
        cum5 = kline_stats.get("cum_pct_5d")
        if cum5 is not None and cum5 > 20:
            return f"近 5 日累计涨幅过高 ({cum5:.1f}% > 20%)"
        # 低流动性
        avg_amount_100mil = amount_stats.get("avg_amount_trimmed_100mil")
        if avg_amount_100mil is not None and avg_amount_100mil < 1.2:
            return f"低流动性 (日均成交 {avg_amount_100mil:.2f} 亿 < 1.2)"
        # 换手率过热
        tov = kline_stats.get("turnover_rate_latest")
        if tov is not None and tov > 20:
            return f"换手率过热 ({tov:.1f}% > 20%)"
        return None

    # ---------------- 信号判定 ----------------

    def _compute_signals(
        self,
        symbol: str,
        kline_stats: Dict[str, Any],
        pe_pct: Optional[Dict[str, Any]],
        dividend: Optional[Dict[str, Any]],
        in_lhb_set: bool,
    ) -> Dict[str, int]:
        """返回 7 个信号的命中值（0 or 1）。"""
        # s_val: PE 分位 < 20
        s_val = 0
        if pe_pct and pe_pct.get("percentile") is not None:
            try:
                s_val = 1 if float(pe_pct["percentile"]) < 20 else 0
            except Exception:
                s_val = 0

        # s_lhb: 近 10 日在龙虎榜（candidate_pool 已给集合）
        s_lhb = 1 if in_lhb_set else 0

        # s_macd: 近 3 日 MACD 金叉
        macd = kline_stats.get("macd") or {}
        s_macd = 1 if macd.get("golden_cross_in_last_3d") else 0

        # s_rsi: RSI14 < 40
        rsi14 = kline_stats.get("rsi14")
        s_rsi = 0
        if rsi14 is not None:
            try:
                s_rsi = 1 if float(rsi14) < 40 else 0
            except Exception:
                s_rsi = 0

        # s_div: 股息率 > 3%（回测验证：>3% 比 ≥5% 日均期望收益高 57%）
        s_div = 0
        if dividend and dividend.get("dividend_yield_pct") is not None:
            try:
                s_div = 1 if float(dividend["dividend_yield_pct"]) > 3 else 0
            except Exception:
                s_div = 0

        # s_pat: K 线反转形态
        pattern = kline_stats.get("candle_pattern")
        s_pat = 1 if pattern in ("hammer", "bullish_engulfing") else 0

        # s_tov: 换手率反向过滤已在一票否决，这里仅输出命中值
        tov = kline_stats.get("turnover_rate_latest")
        s_tov = 1 if (tov is not None and tov <= 15) else 0

        return {
            "s_val": s_val,
            "s_lhb": s_lhb,
            "s_macd": s_macd,
            "s_rsi": s_rsi,
            "s_div": s_div,
            "s_pat": s_pat,
            "s_tov": s_tov,
        }

    # ---------------- 入场规则分类 ----------------

    def _classify(self, signals: Dict[str, int]) -> Optional[str]:
        """
        返回 'diamond' / 'short' / None。
        同时命中按钻石优先。
        """
        # 注意：s_lhb/s_div 可能取 2（更强信号），必须用 >=1 否则漏掉这批高 WR 样本
        diamond = (
            signals.get("s_lhb", 0) >= 1
            and signals.get("s_val", 0) >= 1
            and signals.get("s_macd", 0) >= 1
            and signals.get("s_rsi", 0) >= 1
        )
        short = (
            signals.get("s_val", 0) >= 1
            and signals.get("s_div", 0) >= 1
            and signals.get("s_rsi", 0) >= 1
        )
        if diamond:
            return "diamond"
        if short:
            return "short"
        return None

    def _build_snapshot(
        self,
        kline_data: List[Dict[str, Any]],
        kline_stats: Dict[str, Any],
        pe_pct: Optional[Dict[str, Any]],
        pb_pct: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        snap: Dict[str, Any] = {}
        if kline_data:
            last = kline_data[-1]
            snap["close"] = last.get("close")
            snap["date"] = last.get("date")
        if kline_stats:
            if kline_stats.get("rsi14") is not None:
                snap["rsi14"] = round(float(kline_stats["rsi14"]), 2)
            macd = kline_stats.get("macd") or {}
            snap["macd_golden_cross_3d"] = macd.get("golden_cross_in_last_3d", False)
            if kline_stats.get("candle_pattern"):
                snap["candle_pattern"] = kline_stats["candle_pattern"]
            if kline_stats.get("turnover_rate_latest") is not None:
                snap["turnover_rate_pct"] = round(float(kline_stats["turnover_rate_latest"]), 2)
            if kline_stats.get("cum_pct_5d") is not None:
                snap["cum_pct_5d"] = round(float(kline_stats["cum_pct_5d"]), 2)
            # close/高20日 比值：短持 top1 排序用（<0.9 过滤高位股）
            hi20 = kline_stats.get("highest_20d")
            if hi20 and snap.get("close"):
                try:
                    snap["close_over_high20d"] = round(float(snap["close"]) / float(hi20), 3)
                except Exception:
                    pass
        if pe_pct:
            if pe_pct.get("current_pe") is not None:
                snap["pe_ttm"] = pe_pct["current_pe"]
            if pe_pct.get("percentile") is not None:
                snap["pe_percentile_36m"] = pe_pct["percentile"]
        if pb_pct:
            if pb_pct.get("current_pb") is not None:
                snap["pb"] = pb_pct["current_pb"]
            if pb_pct.get("percentile") is not None:
                snap["pb_percentile_36m"] = pb_pct["percentile"]
        return snap

    @staticmethod
    def _rationale(signals: Dict[str, int], rule: str) -> str:
        if rule == "diamond":
            return "钻石：龙虎榜(近10日) + 估值低估(<20%分位) + MACD金叉(近3日) + RSI超卖(<40)"
        return "短持：估值低估(<20%分位) + 股息率>3% + RSI超卖(<40)"

    # ---------------- 主入口 ----------------

    def scan(
        self,
        institutional_n: int = 50,
        repurchase_n: int = 30,
        lxxd_n: int = 40,
        lookback_days: int = 10,
    ) -> Dict[str, Any]:
        """
        一键执行 7.1 全流程。
        """
        import time as _time
        t0 = _time.time()

        # 1) 候选池
        pool = self.candidate_tool.get_pool(
            institutional_n=institutional_n,
            repurchase_n=repurchase_n,
            lxxd_n=lxxd_n,
            lookback_days=lookback_days,
        )
        if "error" in pool:
            return {"error": pool["error"]}

        candidates: List[str] = pool.get("symbols", [])
        lhb_hit_set = set(pool.get("s_lhb_hit_symbols", []))
        sources_by_symbol: Dict[str, List[str]] = pool.get("sources_by_symbol", {})

        # 名字映射（从 候选 各 source 列表拼）
        name_map: Dict[str, str] = {}
        for src_key in ("institutional_stocks", "repurchase_stocks", "lxxd_stocks"):
            for item in pool.get(src_key, []):
                sym = item.get("symbol")
                if sym and sym not in name_map:
                    name_map[sym] = item.get("name", "")

        diamond_hits: List[Dict[str, Any]] = []
        short_hits: List[Dict[str, Any]] = []
        vetoed: List[Dict[str, Any]] = []
        no_signal: List[str] = []

        for sym in candidates:
            name = name_map.get(sym, "")

            # kline 数据
            try:
                kline_data = self.market_data.get_kline(sym, "daily", 30, use_cache=True)
            except Exception as e:
                vetoed.append({"symbol": sym, "name": name, "reason": f"kline 获取失败: {e}"})
                continue
            if not kline_data:
                vetoed.append({"symbol": sym, "name": name, "reason": "kline 数据为空"})
                continue

            try:
                kline_stats = _compute_kline_stats(kline_data) or {}
            except Exception:
                kline_stats = {}
            try:
                amount_stats = _compute_amount_stats(kline_data) or {}
            except Exception:
                amount_stats = {}

            # 一票否决
            veto_reason = self._check_veto(sym, name, kline_data, kline_stats, amount_stats)
            if veto_reason:
                vetoed.append({"symbol": sym, "name": name, "reason": veto_reason})
                continue

            # 估值（PE 分位）
            try:
                pe_pct = self.valuation_svc.calculate_pe_percentile(sym, months=36)
            except Exception:
                pe_pct = None

            # 预判 s_val 与 s_rsi，用于短路 dividend 调用（短持要求 s_val & s_div & s_rsi）
            s_val_pre = 0
            if pe_pct and pe_pct.get("percentile") is not None:
                try:
                    s_val_pre = 1 if float(pe_pct["percentile"]) < 20 else 0
                except Exception:
                    s_val_pre = 0
            rsi14 = kline_stats.get("rsi14")
            s_rsi_pre = 0
            if rsi14 is not None:
                try:
                    s_rsi_pre = 1 if float(rsi14) < 40 else 0
                except Exception:
                    s_rsi_pre = 0
            s_lhb_pre = 1 if sym in lhb_hit_set else 0

            # 钻石=lhb&val&macd&rsi，短持=val&div&rsi。
            # 只有 (s_val=1 AND s_rsi=1) 才有短持可能，才需要查 dividend。
            # 钻石不要求 s_div，所以其他情况跳过 dividend 调用。
            dividend = None
            if s_val_pre == 1 and s_rsi_pre == 1:
                try:
                    dividend = self.valuation_svc.get_dividend_yield(sym)
                except Exception:
                    dividend = None

            # 7 个信号（dividend 可能是 None，_compute_signals 已兼容）
            signals = self._compute_signals(sym, kline_stats, pe_pct, dividend, sym in lhb_hit_set)

            # 分类
            rule = self._classify(signals)
            if rule is None:
                no_signal.append(sym)
                continue

            # 短持命中才算 PB 分位（供价值陷阱过滤用；钻石不需要）
            pb_pct = None
            if rule == "short":
                try:
                    pb_pct = self.valuation_svc.calculate_pb_percentile(sym, months=36)
                except Exception:
                    pb_pct = None

            snapshot = self._build_snapshot(kline_data, kline_stats, pe_pct, pb_pct)
            if dividend and dividend.get("dividend_yield_pct") is not None:
                snapshot["dividend_yield_pct"] = dividend["dividend_yield_pct"]

            hit = {
                "symbol": sym,
                "name": name,
                "sources": sources_by_symbol.get(sym, []),
                "signals": signals,
                "snapshot": snapshot,
                "rationale": self._rationale(signals, rule),
            }
            (diamond_hits if rule == "diamond" else short_hits).append(hit)

        # 短持分档：PB≤60 价值陷阱护栏下，RSI14 深度/标准两档
        #  - deep:     RSI14 < 26（样本稀缺但 WR 最高），按 rsi14 升序
        #  - standard: 26 ≤ RSI14 < 30（深度之外的中档，日均约 1 只），按 PE 分位升序
        # LLM 入场按"深度 > 标准 > 钻石"优先级填充，总上限 3 只
        def _pb_ok(snap: Dict[str, Any]) -> bool:
            pb_p = snap.get("pb_percentile_36m")
            return not (pb_p is not None and pb_p > 60)

        short_hits_deep: List[Dict[str, Any]] = []
        short_hits_standard: List[Dict[str, Any]] = []
        for h in short_hits:
            snap = h.get("snapshot") or {}
            rsi = snap.get("rsi14")
            if rsi is None or not _pb_ok(snap):
                continue
            if rsi < 26:
                short_hits_deep.append(h)
            elif rsi < 30:
                short_hits_standard.append(h)

        short_hits_deep.sort(key=lambda h: h["snapshot"]["rsi14"])
        # 标准档按 PE 分位升序（最低估优先，回测验证优于 RSI 排序）
        short_hits_standard.sort(key=lambda h: h["snapshot"].get("pe_percentile_36m") or 100.0)
        # 钻石按信号总和降序（同分按 rsi14 升序）
        diamond_hits.sort(key=lambda h: (
            -sum((h.get("signals") or {}).values()),
            (h.get("snapshot") or {}).get("rsi14") or 100.0,
        ))

        elapsed = _time.time() - t0
        result = {
            "date": pool.get("date") or datetime.now().strftime("%Y%m%d"),
            "diamond_hits": diamond_hits,
            "short_hits_deep": short_hits_deep,          # ⭐ 优先级 #1（日均 0.44）
            "short_hits_standard": short_hits_standard,  # ⭐ 优先级 #2（日均 1.04）
            "short_hits": short_hits,                    # 全集（供调试）
            "vetoed": vetoed,
            "no_signal": no_signal,
            "stats": {
                "candidate_total": len(candidates),
                "diamond": len(diamond_hits),
                "short_deep": len(short_hits_deep),
                "short_standard": len(short_hits_standard),
                "short": len(short_hits),
                "vetoed": len(vetoed),
                "no_signal": len(no_signal),
                "elapsed_sec": round(elapsed, 1),
            },
        }
        logger.info(
            f"[strategy_scan] 候选 {len(candidates)} → "
            f"深度 {len(short_hits_deep)} + 标准 {len(short_hits_standard)} + 钻石 {len(diamond_hits)}"
            f"(全集 {len(short_hits)}) + 否决 {len(vetoed)}，耗时 {elapsed:.1f}s"
        )
        return result
