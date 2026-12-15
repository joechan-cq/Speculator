"""Strategy Scan Tool
策略扫描工具 — **脚本内直接返回短持命中标的**，无需 LLM 对每只候选逐一判定。

内部编排：
    candidate_pool_get → ~120 候选（红利 40 + 低波 10 + 回购 30 + 连跌 20 + 齐跌 20）
    → 对每只：读本地 kline + 本地 valuation
                → 算 6 个信号（s_val/s_rsi/s_div/s_macd/s_pat/s_tov）
                → 查一票否决（低流动性/亏损/涨停/5日累涨>20/换手率>20/ST）
                → 按 7.1 入场规则分类（深度 / 标准）
    → 返回 {short_hits_deep, short_hits_standard, short_hits, vetoed, no_signal}

LLM 收到的直接是命中标的 + 必要字段，省掉 60-80% token。

策略对应 `src/agents/trading_agent/skills/a_share_strategy.md` 7.1：
- 短持深度：s_val & s_div & s_rsi + rsi14<26 + PB≤60（T+3-T+5 窗口）
- 短持标准：s_val & s_div & s_rsi + 26≤rsi14<30 + PB≤60（T+3-T+5 窗口）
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
        "脚本内直接执行 7.1 入场规则（短持两档），返回已命中的标的和必要字段。"
        "省掉 LLM 对每只候选逐一调工具 + 判定的 token 消耗。"
    )

    tools = [
        (
            "scan",
            "一键扫描：候选池 + 信号判定 + 一票否决 + 分类命中。LLM 直接看结果下单。",
            "scan",
            {
                "dividend_n": {"type": "integer", "description": "中证红利高股息 top（短持主力源）", "default": 40},
                "dividend_lowvol_n": {"type": "integer", "description": "红利低波 100 top（补充高股息源）", "default": 10},
                "repurchase_n": {"type": "integer", "description": "回购 top", "default": 20},
                "lxxd_n": {"type": "integer", "description": "连跌 top（深度超卖已由深跌池覆盖）", "default": 10},
                "ljqd_n": {"type": "integer", "description": "量价齐跌 top（深度超卖已由深跌池覆盖）", "default": 10},
                "deep_drop_n": {"type": "integer", "description": "深跌池 top（#4/#5 深超卖策略专用候选，按累跌幅排序）", "default": 50},
                "low_pe_n": {"type": "integer", "description": "低估值池 top（#3 中持深值主力源：本地估值 36 月 PE 分位 <10 top n）", "default": 50},
                "lookback_days": {"type": "integer", "description": "龙虎榜回溯天数", "default": 10},
            },
            {
                "date": "扫描基准日期",
                "short_hits_deep": "⭐ 优先级 #1：短持深度（RSI14<26 & PB≤60，按 RSI 升序，T+5 窗口）",
                "short_hits_standard": "⭐ 优先级 #2：短持标准（26≤RSI14<30 & PB≤60，按 PE 分位升序，T+5 窗口）",
                "middle_value_hits": "⭐ 优先级 #3：中持深值（PE 分位<10 & 26≤RSI14<35，按 PE 分位升序，T+10 窗口）",
                "deep_drop_hits_t2": "⭐ 优先级 #4：深超卖+累跌 T+2 死持（RSI≤25 + 20日累跌≤-20% + PE分位≤30 + 阴线放量，按累跌深度排序）",
                "deep_drop_hits_t1": "⭐ 优先级 #5：深超卖+主力 T+1 死持（RSI≤25 + 20日累跌≤-15% + PE分位≤30 + 主力5日净流入>0，按主力流入降序）",
                "short_hits": "短持全集（RSI14<40，仅供调试参考，入场不要用）",
                "vetoed": "被一票否决的候选：list of {symbol, name, reason}",
                "no_signal": "候选池里未命中短持的 symbol 列表",
                "stats": "统计：candidate_total/short_deep/short_standard/middle_value/deep_drop_t2/deep_drop_t1/short/vetoed/no_signal/elapsed_sec",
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
        if pct_change_today is not None and pct_change_today <= -9.8:
            return f"当日已跌停 ({pct_change_today:.1f}%)"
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
    ) -> Dict[str, int]:
        """返回 6 个信号的命中值（0 or 1）。"""
        # s_val: PE 分位 < 20
        s_val = 0
        if pe_pct and pe_pct.get("percentile") is not None:
            try:
                s_val = 1 if float(pe_pct["percentile"]) < 20 else 0
            except Exception:
                s_val = 0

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

        # s_div: 股息率 > 5%（对齐回测 WEAK_DIVIDEND_PCT；3% 门槛纳入周期股/消费股的"假高股息"，WR 从 65% 降至 59%）
        s_div = 0
        if dividend and dividend.get("dividend_yield_pct") is not None:
            try:
                s_div = 1 if float(dividend["dividend_yield_pct"]) > 5 else 0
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
            "s_macd": s_macd,
            "s_rsi": s_rsi,
            "s_div": s_div,
            "s_pat": s_pat,
            "s_tov": s_tov,
        }

    # ---------------- 入场规则分类 ----------------

    def _classify(self, signals: Dict[str, int]) -> Optional[str]:
        """返回 'short' / None。"""
        short = (
            signals.get("s_val", 0) >= 1
            and signals.get("s_div", 0) >= 1
            and signals.get("s_rsi", 0) >= 1
        )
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
        # 新增字段（#4/#5 深超卖策略用）：cum_pct_20d / vol_ratio_20d / body_pct / is_bullish
        if kline_data and len(kline_data) >= 21:
            try:
                today_close = float(kline_data[-1].get("close") or 0)
                close_21_ago = float(kline_data[-21].get("close") or 0)
                if close_21_ago > 0:
                    snap["cum_pct_20d"] = round((today_close / close_21_ago - 1) * 100, 2)
            except Exception:
                pass
        if kline_data and len(kline_data) >= 20:
            try:
                vols = [float(k.get("volume") or 0) for k in kline_data[-20:]]
                avg_vol = sum(vols) / len(vols) if vols else 0
                today_vol = float(kline_data[-1].get("volume") or 0)
                if avg_vol > 0:
                    snap["vol_ratio_20d"] = round(today_vol / avg_vol, 3)
            except Exception:
                pass
        if kline_stats and kline_stats.get("latest_candle"):
            lc = kline_stats["latest_candle"]
            if lc.get("body_pct") is not None:
                snap["body_pct"] = lc["body_pct"]
            if lc.get("is_bullish") is not None:
                snap["is_bullish"] = lc["is_bullish"]
        return snap

    @staticmethod
    def _rationale(signals: Dict[str, int], rule: str) -> str:
        return "短持：估值低估(<20%分位) + 股息率>5% + RSI超卖(<40)"

    # ---------------- 主入口 ----------------

    def scan(
        self,
        dividend_n: int = 40,
        dividend_lowvol_n: int = 10,
        repurchase_n: int = 20,
        lxxd_n: int = 10,
        ljqd_n: int = 10,
        deep_drop_n: int = 50,
        low_pe_n: int = 50,
        lookback_days: int = 10,
    ) -> Dict[str, Any]:
        """
        一键执行 7.1 全流程。
        """
        import time as _time
        t0 = _time.time()

        # 1) 候选池（主池 + 深跌池）
        pool = self.candidate_tool.get_pool(
            dividend_n=dividend_n,
            dividend_lowvol_n=dividend_lowvol_n,
            repurchase_n=repurchase_n,
            lxxd_n=lxxd_n,
            ljqd_n=ljqd_n,
            deep_drop_n=deep_drop_n,
            low_pe_n=low_pe_n,
            lookback_days=lookback_days,
        )
        if "error" in pool:
            return {"error": pool["error"]}

        candidates: List[str] = pool.get("symbols", [])
        sources_by_symbol: Dict[str, List[str]] = pool.get("sources_by_symbol", {})

        # 初始化 market_data_tool（用于大宗交易、主力资金等辅助查询）
        try:
            from .market_data_tool import MarketDataTool
            if not hasattr(self, "_market_data_tool"):
                self._market_data_tool = MarketDataTool()
        except Exception as e:
            logger.warning(f"[strategy_scan] MarketDataTool 初始化失败：{e}")

        # 大宗交易活跃榜 → 用于 #1 深度 / #2 标准档的反指过滤（深度超卖股大宗活跃=减持/出货）
        # 回测验证：#1/#2 剔除后 T+5 WR +2.3pct；#3 中持深值不剔（大宗对温和超卖是吸筹信号）
        block_active_syms: set = set()
        try:
            bt = self._market_data_tool.get_block_trade_active() if hasattr(self, "_market_data_tool") else {}
            for row in (bt.get("data") or []):
                sym = row.get("symbol")
                if sym:
                    block_active_syms.add(str(sym).zfill(6))
            logger.debug(f"[strategy_scan] 大宗活跃榜 {len(block_active_syms)} 只，用于 #1/#2 反指过滤")
        except Exception as e:
            logger.warning(f"[strategy_scan] 大宗活跃榜获取失败：{e}，不启用 s_block 过滤")

        # 名字映射（从 候选 各 source 列表拼）
        name_map: Dict[str, str] = {}
        for src_key in ("dividend_stocks", "dividend_lowvol_stocks", "repurchase_stocks", "lxxd_stocks", "ljqd_stocks", "deep_drop_stocks"):
            for item in pool.get(src_key, []):
                sym = item.get("symbol")
                if sym and sym not in name_map:
                    name_map[sym] = item.get("name", "")

        short_hits: List[Dict[str, Any]] = []
        deep_candidates: List[Dict[str, Any]] = []  # #4/#5 候选暂存（RSI≤25 且 PE 低位的所有股）
        mid_value_candidates: List[Dict[str, Any]] = []  # #3 候选暂存（PE 分位 <10 & 26≤RSI<35，不要求 s_div）
        vetoed: List[Dict[str, Any]] = []
        no_signal: List[str] = []
        deep_drop_syms_set = set(pool.get("deep_drop_symbols", []))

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
            # 短持=val&div&rsi。只有 (s_val=1 AND s_rsi=1) 才有短持可能，才需要查 dividend。
            dividend = None
            if s_val_pre == 1 and s_rsi_pre == 1:
                try:
                    dividend = self.valuation_svc.get_dividend_yield(sym)
                except Exception:
                    dividend = None

            # 6 个信号（dividend 可能是 None，_compute_signals 已兼容）
            signals = self._compute_signals(sym, kline_stats, pe_pct, dividend)

            # #4/#5 深超卖预判（在 short classify 之前，不要求 s_div）
            # 条件：RSI≤25 + PE 分位≤30 + 20日累跌≥15% + 非大宗活跃股
            pe_p_val = None
            if pe_pct and pe_pct.get("percentile") is not None:
                try: pe_p_val = float(pe_pct["percentile"])
                except Exception as _e: logger.debug(f"[deep] {sym} PE 分位转换失败: {pe_pct.get('percentile')!r} ({_e})")
            rsi_val = None
            if rsi14 is not None:
                try: rsi_val = float(rsi14)
                except Exception as _e: logger.debug(f"[deep] {sym} RSI14 转换失败: {rsi14!r} ({_e})")
            maybe_deep = (rsi_val is not None and rsi_val <= 25
                          and pe_p_val is not None and pe_p_val <= 30
                          and sym not in block_active_syms)
            if maybe_deep:
                # 构建带 #4/#5 字段的 snapshot（会算 cum_pct_20d / vol_ratio_20d / body_pct / is_bullish）
                deep_snap = self._build_snapshot(kline_data, kline_stats, pe_pct)
                cum20 = deep_snap.get("cum_pct_20d")
                if cum20 is not None and cum20 <= -15:
                    deep_candidates.append({
                        "symbol": sym,
                        "name": name,
                        "sources": sources_by_symbol.get(sym, []),
                        "signals": signals,
                        "snapshot": deep_snap,
                        "_cum20": cum20,
                        "_body_pct": deep_snap.get("body_pct"),
                        "_is_bullish": deep_snap.get("is_bullish"),
                        "_vol_ratio": deep_snap.get("vol_ratio_20d"),
                    })

            # #3 中持深值预判（PE 分位<10 & 26≤RSI<35，不要求 s_div）
            # 独立旁路，不走 _classify 的 s_div 壁垒：价值陷阱已由 PE 分位本身控制
            maybe_mid = (rsi_val is not None and 26 <= rsi_val < 35
                         and pe_p_val is not None and pe_p_val < 10)
            if maybe_mid:
                mid_snap = self._build_snapshot(kline_data, kline_stats, pe_pct)
                mid_value_candidates.append({
                    "symbol": sym,
                    "name": name,
                    "sources": sources_by_symbol.get(sym, []),
                    "signals": signals,
                    "snapshot": mid_snap,
                })

            # 分类（只保留短持 - #1/#2 用；#3 走独立旁路 mid_value_candidates）
            rule = self._classify(signals)
            if rule is None:
                no_signal.append(sym)
                continue

            pb_pct = None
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
            short_hits.append(hit)

        # 短持分档：PB≤60 价值陷阱护栏下，RSI14 深度/标准两档
        #  - deep:     RSI14 < 26（样本稀缺但 WR 最高），按 rsi14 升序
        #  - standard: 26 ≤ RSI14 < 30（深度之外的中档，日均约 1 只），按 PE 分位升序
        # LLM 入场按"深度 > 标准"优先级填充，总上限 3 只
        def _pb_ok(snap: Dict[str, Any]) -> bool:
            pb_p = snap.get("pb_percentile_36m")
            return not (pb_p is not None and pb_p > 60)

        short_hits_deep: List[Dict[str, Any]] = []
        short_hits_standard: List[Dict[str, Any]] = []
        middle_value_hits: List[Dict[str, Any]] = []
        deep_drop_hits_t2: List[Dict[str, Any]] = []  # #4
        deep_drop_hits_t1: List[Dict[str, Any]] = []  # #5
        # 五档按优先级分类，同股多档归属时保留高优先级
        # 新优先级（按 PL 降序 + 兑现速度）：#1 深度 > #4 T+2 > #5 T+1 > #2 标准 > #3 中持
        _seen_syms: set = set()

        # #1 深度（+ 剔除大宗交易活跃股：回测验证为反指）
        for h in short_hits:
            snap = h.get("snapshot") or {}
            rsi = snap.get("rsi14")
            sym = h.get("symbol")
            if rsi is None or not _pb_ok(snap) or rsi >= 26:
                continue
            if sym in block_active_syms:
                continue
            short_hits_deep.append(h)
            _seen_syms.add(sym)

        # #4 深超卖+累跌 T+2
        for dc in deep_candidates:
            sym = dc["symbol"]
            if sym in _seen_syms:
                continue
            cum20 = dc.get("_cum20")
            body = dc.get("_body_pct")
            vol_r = dc.get("_vol_ratio")
            is_bull = dc.get("_is_bullish")
            if (cum20 is not None and cum20 <= -20
                and body is not None and body > 8
                and vol_r is not None and vol_r > 1.5
                and is_bull is False):
                deep_drop_hits_t2.append({
                    "symbol": sym, "name": dc["name"],
                    "sources": dc["sources"], "signals": dc["signals"],
                    "snapshot": dc["snapshot"],
                    "rationale": f"#4 深超卖+累跌 T+2: RSI={dc['snapshot'].get('rsi14')}, 20日累跌={cum20:.1f}%, PE分位={dc['snapshot'].get('pe_percentile_36m')}%",
                })
                _seen_syms.add(sym)

        # #5 深超卖+主力 T+1（需查 main_fund_cum5d）
        for dc in deep_candidates:
            sym = dc["symbol"]
            if sym in _seen_syms:
                continue
            cum20 = dc.get("_cum20")
            if cum20 is None or cum20 > -15:
                continue
            try:
                flow = self._market_data_tool.get_main_force_flow(target_type="stock", symbol=sym) if hasattr(self, "_market_data_tool") else None
            except Exception:
                flow = None
            main_cum5d = None
            if flow and flow.get("trend"):
                main_cum5d = flow["trend"].get("cum_5d_main_force_net")
            if main_cum5d is not None and main_cum5d > 0:
                snap = dc["snapshot"]
                snap["main_fund_cum5d_yuan"] = main_cum5d
                deep_drop_hits_t1.append({
                    "symbol": sym, "name": dc["name"],
                    "sources": dc["sources"], "signals": dc["signals"],
                    "snapshot": snap,
                    "rationale": f"#5 深超卖+主力 T+1: RSI={snap.get('rsi14')}, 20日累跌={cum20:.1f}%, 主力5日净流入={main_cum5d/1e8:.2f}亿",
                })
                _seen_syms.add(sym)

        # #2 标准（+ 剔除大宗交易活跃股）
        for h in short_hits:
            snap = h.get("snapshot") or {}
            sym = h.get("symbol")
            rsi = snap.get("rsi14")
            if sym in _seen_syms or rsi is None or not _pb_ok(snap):
                continue
            if sym in block_active_syms:
                continue
            if 26 <= rsi < 30:
                short_hits_standard.append(h)
                _seen_syms.add(sym)

        # #3 中持深值（PE 分位<10 & 26≤RSI<35，不要求 PB，不要求 s_div）
        # 走独立 mid_value_candidates 旁路，避开 _classify 的 s_div 壁垒
        # 回测验证：档3 中值股大多数不是高股息（珀莱雅/中国铝业/云铝 s_div=0），
        # 卡 s_div 会把真正低估值股全漏掉；PE 分位<10 本身就是价值陷阱护栏。
        for mc in mid_value_candidates:
            sym = mc["symbol"]
            if sym in _seen_syms:
                continue
            middle_value_hits.append({
                "symbol": sym, "name": mc["name"],
                "sources": mc["sources"], "signals": mc["signals"],
                "snapshot": mc["snapshot"],
                "rationale": f"#3 中持深值 T+10: RSI={mc['snapshot'].get('rsi14')}, PE分位={mc['snapshot'].get('pe_percentile_36m')}%",
            })
            _seen_syms.add(sym)

        short_hits_deep.sort(key=lambda h: h["snapshot"]["rsi14"])
        short_hits_standard.sort(key=lambda h: h["snapshot"].get("pe_percentile_36m") or 100.0)
        middle_value_hits.sort(key=lambda h: h["snapshot"].get("pe_percentile_36m") or 100.0)
        # #4 按累跌深度排序（跌越深越优先）
        deep_drop_hits_t2.sort(key=lambda h: h["snapshot"].get("cum_pct_20d") or 0)
        # #5 按主力净流入降序
        deep_drop_hits_t1.sort(key=lambda h: h["snapshot"].get("main_fund_cum5d_yuan") or 0, reverse=True)

        elapsed = _time.time() - t0
        result = {
            "date": pool.get("date") or datetime.now().strftime("%Y%m%d"),
            "short_hits_deep": short_hits_deep,          # ⭐ 优先级 #1（深度 RSI<26 & PB≤60，T+5 窗口）
            "short_hits_standard": short_hits_standard,  # ⭐ 优先级 #2（标准 26≤RSI<30 & PB≤60，T+5 窗口）
            "middle_value_hits": middle_value_hits,      # ⭐ 优先级 #3（中持深值 PE<10 & 26≤RSI<35，T+10 窗口）
            "deep_drop_hits_t2": deep_drop_hits_t2,      # ⭐ 优先级 #4（深超卖+累跌，T+2 死持）
            "deep_drop_hits_t1": deep_drop_hits_t1,      # ⭐ 优先级 #5（深超卖+主力，T+1 死持）
            "short_hits": short_hits,                    # 全集（供调试）
            "vetoed": vetoed,
            "no_signal": no_signal,
            "stats": {
                "candidate_total": len(candidates),
                "short_deep": len(short_hits_deep),
                "short_standard": len(short_hits_standard),
                "middle_value": len(middle_value_hits),
                "deep_drop_t2": len(deep_drop_hits_t2),
                "deep_drop_t1": len(deep_drop_hits_t1),
                "short": len(short_hits),
                "vetoed": len(vetoed),
                "no_signal": len(no_signal),
                "elapsed_sec": round(elapsed, 1),
            },
        }
        logger.info(
            f"[strategy_scan] 候选 {len(candidates)} → "
            f"#1深度 {len(short_hits_deep)} + #2标准 {len(short_hits_standard)} + #3中持 {len(middle_value_hits)}"
            f" + #4深超卖T+2 {len(deep_drop_hits_t2)} + #5深超卖T+1 {len(deep_drop_hits_t1)}"
            f"(短持全集 {len(short_hits)}) + 否决 {len(vetoed)}，耗时 {elapsed:.1f}s"
        )
        return result
