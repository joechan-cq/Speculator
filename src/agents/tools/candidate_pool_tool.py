"""Candidate Pool Tool
候选池工具 - 生成每日候选股列表

两个独立通道：
1) 主池（#1/#2/#3 三档用，~85 只）：
   - 中证红利 top 40 + 红利低波 top 10 + 回购 top 20 + 连跌 top 10 + 齐跌 top 10
   - 覆盖"高股息+价值+温和超卖"类目标
   - 2026-12-04 瘦身：深跌池接管超卖源后，lxxd/ljqd/回购各缩减一半

2) 深跌池（#4/#5 深超卖策略专用，~50 只）：
   - 全市场 20 日累计跌幅 top 50（合并 lxxd+ljqd，按累跌幅排序）
   - 捕获 "RSI≤25 + 20日累跌≥15% + PE 低位" 的深超卖反弹机会
   - 和主池重叠度低（主池偏价值蓝筹，深跌池偏小中盘周期/消费）
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import akshare as ak
import pandas as pd

from ..base_tool import BaseTool
from ...market_data.valuation_data import _load_local_valuation

from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_LOCAL_VAL_DIR = _PROJECT_ROOT / "data" / "market_data" / "valuation"
_LOCAL_KLINE_DIR = _PROJECT_ROOT / "data" / "market_data" / "kline"


class CandidatePoolTool(BaseTool):
    """
    候选池工具

    子工具：
    - get: 获取当日候选池（≤100 只，红利 + 回购 + 连跌 合并去重）
    """

    name = "candidate_pool"
    description = (
        "生成 7.1 选股信号判定的每日候选股列表（≤ 180 只）："
        "中证红利 top 40 + 红利低波100 top 10 + 回购 top 20 + 连跌 top 10 + 量价齐跌 top 10 + 低估值 top 50 + 深跌 top 50，合并去重。"
        "优先用 strategy_scan 一键执行；本工具用于 fallback 场景。"
    )

    tools = [
        (
            "get",
            "获取候选池：中证红利 + 红利低波100 + 回购 + 连跌 + 量价齐跌，合并去重",
            "get_pool",
            {
                "dividend_n": {
                    "type": "integer",
                    "description": "中证红利（000922）成分股取几只（高股息候选，短持策略主力源）",
                    "default": 40,
                },
                "dividend_lowvol_n": {
                    "type": "integer",
                    "description": "红利低波 100（930955）成分股取几只（高股息+低波，7.4 避险白名单同风格）",
                    "default": 10,
                },
                "repurchase_n": {
                    "type": "integer",
                    "description": "股票回购实施中取几只（按已回购金额降序）",
                    "default": 20,
                },
                "lxxd_n": {
                    "type": "integer",
                    "description": "连续下跌股取几只（近似 RSI 超卖，深度超卖股已由深跌池覆盖）",
                    "default": 10,
                },
                "ljqd_n": {
                    "type": "integer",
                    "description": "量价齐跌股取几只（恐慌抛售，深度超卖股已由深跌池覆盖）",
                    "default": 10,
                },
                "low_pe_n": {
                    "type": "integer",
                    "description": "低估值池取几只（本地估值 36 月 PE 分位 <10 top n，#3 中持深值主力源）",
                    "default": 50,
                },
                "deep_drop_n": {
                    "type": "integer",
                    "description": "深跌池取几只（lxxd+ljqd 合并按累跌幅排序 top，用于 #4/#5 深超卖策略）",
                    "default": 50,
                },
                "date": {
                    "type": "string",
                    "description": "查询截止日期 YYYYMMDD，默认今天",
                    "default": "",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "（保留兼容性，当前未使用）",
                    "default": 10,
                },
            },
            {
                "date": "查询截止日期",
                "count": "去重后候选股数量",
                "dividend_stocks": "中证红利高股息候选（symbol/name/added_date）",
                "dividend_lowvol_stocks": "红利低波 100 候选（symbol/name/added_date）",
                "repurchase_stocks": "回购候选（symbol/name/repurchased_yuan/progress）",
                "lxxd_stocks": "连续下跌候选（symbol/name/decline_days/decline_pct/industry）",
                "ljqd_stocks": "量价齐跌候选（symbol/name/ljqd_days/stage_pct/industry）",
                "low_pe_stocks": "低估值候选（symbol/name/pe_ttm/pe_percentile_36m），36 月 PE 分位 <10",
                "symbols": "去重合并后的股票代码列表（供下游逐只做信号判定）",
                "sources_by_symbol": "{symbol: [sources]} — 每只命中的来源列表（dividend/dividend_lowvol/repurchase/lxxd/ljqd/low_pe/deep_drop），可同时在多源命中",
            },
        ),
    ]

    def _initialize(self):
        pass

    # ------------------------------------------------------------
    # 股票回购实施中 top M
    # ------------------------------------------------------------

    def _get_repurchase_top(self, n: int) -> List[Dict[str, Any]]:
        """筛"实施中"回购公告，按已回购金额降序 top n。"""
        try:
            df = ak.stock_repurchase_em()
            if df is None or df.empty:
                return []

            # 兼容字段名
            symbol_col = next((c for c in df.columns if c in ("股票代码", "代码")), None)
            name_col = next((c for c in df.columns if c in ("股票简称", "股票名称")), None)
            progress_col = next((c for c in df.columns if "进度" in c), None)
            amount_col = next(
                (c for c in df.columns if "已回购金额" in c or (c.startswith("已回购") and "金额" in c)),
                None,
            )
            if not (symbol_col and progress_col and amount_col):
                logger.warning(f"[candidate_pool] 回购接口字段不全，cols={list(df.columns)}")
                return []

            # 筛"实施中"
            df = df[df[progress_col].astype(str).str.contains("实施中|完成", na=False)]
            df = df.copy()
            df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)
            df = df[df[amount_col] > 0]
            if df.empty:
                return []

            # 只留主板 00 + 60
            df["_sym"] = df[symbol_col].astype(str).str.zfill(6)
            df = df[df["_sym"].str.startswith(("00", "60"))]
            if df.empty:
                return []

            # 同一股票取最新一条（按公告日期）——回购公告可能多次更新
            date_col = next((c for c in df.columns if "公告日期" in c or "起始时间" in c), None)
            if date_col:
                df = df.sort_values(date_col, ascending=False).drop_duplicates("_sym", keep="first")

            top = df.sort_values(amount_col, ascending=False).head(n)
            out = []
            for _, row in top.iterrows():
                out.append({
                    "symbol": str(row["_sym"]),
                    "name": str(row[name_col]) if name_col else "",
                    "repurchased_yuan": float(row[amount_col]),
                    "progress": str(row[progress_col]),
                })
            return out
        except Exception as e:
            logger.error(f"[candidate_pool] 回购候选获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 连续下跌股 top K（stock_rank_lxxd_ths）
    # ------------------------------------------------------------

    def _get_lxxd_top(self, n: int) -> List[Dict[str, Any]]:
        """近似 RSI 超卖候选：取"连续下跌天数"最多的 top n（同天数内按累计跌幅深度排序）。"""
        if n <= 0:
            return []
        try:
            df = ak.stock_rank_lxxd_ths()
            if df is None or df.empty:
                return []

            df = df.copy()
            df["_sym"] = df["股票代码"].astype(str).str.zfill(6)
            df = df[df["_sym"].str.startswith(("00", "60"))]
            if df.empty:
                return []

            df["连涨天数"] = pd.to_numeric(df["连涨天数"], errors="coerce").fillna(0)
            df["连续涨跌幅"] = pd.to_numeric(df["连续涨跌幅"], errors="coerce").fillna(0)
            # 连跌天数降序 → 累计跌幅升序（跌越深越靠前）
            top = df.sort_values(["连涨天数", "连续涨跌幅"], ascending=[False, True]).head(n)

            out = []
            for _, row in top.iterrows():
                out.append({
                    "symbol": str(row["_sym"]),
                    "name": str(row["股票简称"]),
                    "decline_days": int(row["连涨天数"]),
                    "decline_pct": float(row["连续涨跌幅"]),
                    "industry": str(row.get("所属行业", "")),
                })
            return out
        except Exception as e:
            logger.error(f"[candidate_pool] 连续下跌候选获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 高股息（中证红利）top N
    # ------------------------------------------------------------

    def _get_dividend_top(self, n: int) -> List[Dict[str, Any]]:
        """中证红利（000922）成分股前 n 只，按纳入日期降序（最新入选优先）。

        用途：短持策略的高股息源（s_div ≥ 1 的主力来源），替代龙虎榜成为候选池主力。
        """
        try:
            import akshare as ak
            df = ak.index_stock_cons(symbol="000922")
            # 只保留沪深主板 00/60
            df = df[df["品种代码"].astype(str).str.startswith(("00", "60"))]
            df = df.sort_values("纳入日期", ascending=False).head(n)
            return [
                {
                    "symbol": str(row["品种代码"]),
                    "name": str(row["品种名称"]),
                    "added_date": str(row["纳入日期"]),
                }
                for _, row in df.iterrows()
            ]
        except Exception as e:
            logger.warning(f"[candidate_pool] 高股息候选获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 红利低波 100 (930955) top N
    # ------------------------------------------------------------

    def _get_dividend_lowvol_top(self, n: int) -> List[Dict[str, Any]]:
        """红利低波 100（930955）成分股前 n 只，按纳入日期降序。

        用途：补充高股息候选，和 7.4 避险白名单（大行+长电）同风格。
        与中证红利 000922 有约 60% 重叠（都含银行/电力/高速），去重后净增有限但可提升覆盖质量。
        """
        if n <= 0:
            return []
        try:
            import akshare as ak
            df = ak.index_stock_cons(symbol="930955")
            df = df[df["品种代码"].astype(str).str.startswith(("00", "60"))]
            df = df.sort_values("纳入日期", ascending=False).head(n)
            return [
                {
                    "symbol": str(row["品种代码"]),
                    "name": str(row["品种名称"]),
                    "added_date": str(row["纳入日期"]),
                }
                for _, row in df.iterrows()
            ]
        except Exception as e:
            logger.warning(f"[candidate_pool] 红利低波候选获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 低估值池 top N：全市场按 PE 36 月分位升序（#3 中持深值专用）
    # ------------------------------------------------------------

    def _get_low_pe_top(self, n: int = 50, months: int = 36, pe_pct_max: float = 10.0) -> List[Dict[str, Any]]:
        """低估值池：扫本地 valuation parquet，取 PE 36 月分位最低 n 只。

        用于 #3 中持深值档：破解候选池被红利/回购池局限、PE 深蹲股被漏掉的问题
        （例：云铝/中国铝业/珀莱雅 PE 分位<1% 但不在红利池，先前无法进入 strategy_scan）。

        数据源：`data/market_data/valuation/{symbol}.parquet`（valuation_updater 维护）
        若目录空（数据未拉取），返回 []，不阻塞其他池。
        """
        if n <= 0 or not _LOCAL_VAL_DIR.exists():
            return []
        try:
            files = list(_LOCAL_VAL_DIR.glob("*.parquet"))
            if not files:
                logger.warning(f"[low_pe] 本地估值目录为空：{_LOCAL_VAL_DIR}，返回空池")
                return []

            # 预读 stock_list name_map 用于 ST 过滤 + 补 name
            name_map: Dict[str, str] = {}
            try:
                sl = pd.read_parquet(_PROJECT_ROOT / "data" / "market_data" / "stock_list.parquet")
                name_map = dict(zip(sl["symbol"].astype(str), sl["name"].astype(str)))
            except Exception:
                pass

            rows: List[Dict[str, Any]] = []
            for p in files:
                sym = p.stem
                if not sym.startswith(("00", "60")) or not sym.isdigit() or len(sym) != 6:
                    continue
                name = name_map.get(sym, "")
                if name and ("ST" in name.upper() or name.startswith(("N", "C", "*")) or "退" in name):
                    continue
                # 跳过本地无 kline parquet 的股：进了 strategy_scan 也会降级 akshare，
                # 盘中 170 只补数极易触发限频 → 大批 vetoed as "kline 数据为空"
                if not (_LOCAL_KLINE_DIR / f"{sym}.parquet").exists():
                    continue
                df = _load_local_valuation(sym)
                if df is None or "pe_ttm" not in df.columns or len(df) < 60:
                    continue
                window = df.tail(months * 21)
                pe_series = pd.to_numeric(window["pe_ttm"], errors="coerce").dropna()
                pe_series = pe_series[pe_series > 0]
                if len(pe_series) < 30:
                    continue
                current_pe = float(pe_series.iloc[-1])
                percentile = float((pe_series < current_pe).sum()) / len(pe_series) * 100
                if percentile >= pe_pct_max:
                    continue
                rows.append({
                    "symbol": sym,
                    "name": name,
                    "pe_ttm": round(current_pe, 3),
                    "pe_percentile_36m": round(percentile, 2),
                })

            if not rows:
                return []
            rows.sort(key=lambda r: r["pe_percentile_36m"])
            return rows[:n]
        except Exception as e:
            logger.error(f"[candidate_pool] 低估值池获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 深跌池 top N：全市场按 20 日累计跌幅排序（#4/#5 专用）
    # ------------------------------------------------------------

    def _get_deep_drop_top(self, n: int = 50) -> List[Dict[str, Any]]:
        """深跌池：合并 lxxd+ljqd，按累计跌幅深度排序，取 top n。

        用于 #4 深超卖+累跌 和 #5 深超卖+主力 两档策略的候选源。
        和主池（红利/回购）重叠度低（后者偏大盘价值，前者偏超跌小盘）。
        """
        if n <= 0:
            return []
        try:
            import akshare as ak
            rows = []
            # lxxd 连续下跌（"连续涨跌幅" = 累计跌幅）
            try:
                df1 = ak.stock_rank_lxxd_ths()
                if df1 is not None and not df1.empty:
                    for _, r in df1.iterrows():
                        sym = str(r.get("股票代码", "")).zfill(6)
                        if not sym.startswith(("00", "60")):
                            continue
                        rows.append({
                            "symbol": sym,
                            "name": str(r.get("股票简称", "")),
                            "cum_pct": pd.to_numeric(r.get("连续涨跌幅"), errors="coerce"),
                            "source": "lxxd",
                            "industry": str(r.get("所属行业", "")),
                        })
            except Exception as e:
                logger.warning(f"[deep_drop] lxxd 获取失败: {e}")
            # ljqd 量价齐跌（"阶段涨幅" = 阶段累计）
            try:
                df2 = ak.stock_rank_ljqd_ths()
                if df2 is not None and not df2.empty:
                    for _, r in df2.iterrows():
                        sym = str(r.get("股票代码", "")).zfill(6)
                        if not sym.startswith(("00", "60")):
                            continue
                        # 过滤 ST
                        name = str(r.get("股票简称", ""))
                        if "ST" in name.upper():
                            continue
                        rows.append({
                            "symbol": sym,
                            "name": name,
                            "cum_pct": pd.to_numeric(r.get("阶段涨幅"), errors="coerce"),
                            "source": "ljqd",
                            "industry": str(r.get("所属行业", "")),
                        })
            except Exception as e:
                logger.warning(f"[deep_drop] ljqd 获取失败: {e}")
            if not rows:
                return []
            df = pd.DataFrame(rows)
            df["cum_pct"] = pd.to_numeric(df["cum_pct"], errors="coerce").fillna(0)
            # 同股保留累跌最深的那条
            df = df.sort_values("cum_pct").drop_duplicates("symbol", keep="first")
            # 取 top n (累跌最深)
            df = df.head(n)
            return df.to_dict(orient="records")
        except Exception as e:
            logger.error(f"[candidate_pool] 深跌池获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 量价齐跌 top N (stock_rank_ljqd_ths)
    # ------------------------------------------------------------

    def _get_ljqd_top(self, n: int) -> List[Dict[str, Any]]:
        """量价齐跌股前 n 只（按量价齐跌天数降序，同天数内按阶段涨幅升序）。

        用途：恐慌抛售源，补足 lxxd 没覆盖的"单日放量大跌"（lxxd 只看连跌天数，不看量）。
        注意：含部分真利空股（ST / 暴雷类），需依赖 scorer 的 PE/PB 分位 + s_val 兜底过滤。
        """
        if n <= 0:
            return []
        try:
            import akshare as ak
            df = ak.stock_rank_ljqd_ths()
            if df is None or df.empty:
                return []
            df = df.copy()
            df["_sym"] = df["股票代码"].astype(str).str.zfill(6)
            df = df[df["_sym"].str.startswith(("00", "60"))]
            if df.empty:
                return []
            # 去掉 ST / *ST
            df = df[~df["股票简称"].astype(str).str.contains("ST", na=False)]
            df["量价齐跌天数"] = pd.to_numeric(df["量价齐跌天数"], errors="coerce").fillna(0)
            df["阶段涨幅"] = pd.to_numeric(df["阶段涨幅"], errors="coerce").fillna(0)
            # 齐跌天数降序 → 阶段涨幅升序（跌越深越靠前）
            top = df.sort_values(["量价齐跌天数", "阶段涨幅"], ascending=[False, True]).head(n)
            out = []
            for _, row in top.iterrows():
                out.append({
                    "symbol": str(row["_sym"]),
                    "name": str(row["股票简称"]),
                    "ljqd_days": int(row["量价齐跌天数"]),
                    "stage_pct": float(row["阶段涨幅"]),
                    "industry": str(row.get("所属行业", "")),
                })
            return out
        except Exception as e:
            logger.error(f"[candidate_pool] 量价齐跌候选获取失败：{e}")
            return []

    # ------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------

    def get_pool(
        self,
        dividend_n: int = 40,
        dividend_lowvol_n: int = 10,
        repurchase_n: int = 20,
        lxxd_n: int = 10,
        ljqd_n: int = 10,
        deep_drop_n: int = 50,
        low_pe_n: int = 50,
        date: str = "",
        lookback_days: int = 10,  # 保留兼容性
    ) -> Dict[str, Any]:
        """获取候选池：
        - 主池 (#1/#2/#3 用): 红利 + 低波 + 回购 + 连跌 + 齐跌 + 低估值
        - 深跌池 (#4/#5 用): 按累跌幅排序 top N
        """
        try:
            end_date = date if date else datetime.now().strftime("%Y%m%d")

            div_stocks = self._get_dividend_top(n=dividend_n)
            div_lowvol_stocks = self._get_dividend_lowvol_top(n=dividend_lowvol_n)
            rep_stocks = self._get_repurchase_top(n=repurchase_n)
            lxxd_stocks = self._get_lxxd_top(n=lxxd_n)
            ljqd_stocks = self._get_ljqd_top(n=ljqd_n)
            deep_drop_stocks = self._get_deep_drop_top(n=deep_drop_n)
            low_pe_stocks = self._get_low_pe_top(n=low_pe_n)

            # 合并主池 + 深跌池 → 去重 + 记录来源
            seen = set()
            symbols: List[str] = []
            main_pool_symbols: List[str] = []
            deep_drop_symbols: List[str] = []
            sources_by_symbol: Dict[str, List[str]] = {}
            for src_name, stocks, is_deep_drop in (
                ("dividend", div_stocks, False),
                ("dividend_lowvol", div_lowvol_stocks, False),
                ("repurchase", rep_stocks, False),
                ("lxxd", lxxd_stocks, False),
                ("ljqd", ljqd_stocks, False),
                ("low_pe", low_pe_stocks, False),
                ("deep_drop", deep_drop_stocks, True),
            ):
                for r in stocks:
                    sym = r.get("symbol")
                    if not sym:
                        continue
                    if sym not in seen:
                        seen.add(sym)
                        symbols.append(sym)
                    if is_deep_drop and sym not in deep_drop_symbols:
                        deep_drop_symbols.append(sym)
                    elif not is_deep_drop and sym not in main_pool_symbols:
                        main_pool_symbols.append(sym)
                    sources_by_symbol.setdefault(sym, []).append(src_name)

            logger.debug(
                f"[candidate_pool] 主池 {len(main_pool_symbols)}（红利{len(div_stocks)}+低波{len(div_lowvol_stocks)}+回购{len(rep_stocks)}+连跌{len(lxxd_stocks)}+齐跌{len(ljqd_stocks)}+低估值{len(low_pe_stocks)}）"
                f" + 深跌池 {len(deep_drop_symbols)} → 并集 {len(symbols)}（截止 {end_date}）"
            )
            return {
                "date": end_date,
                "count": len(symbols),
                "dividend_stocks": div_stocks,
                "dividend_lowvol_stocks": div_lowvol_stocks,
                "repurchase_stocks": rep_stocks,
                "lxxd_stocks": lxxd_stocks,
                "ljqd_stocks": ljqd_stocks,
                "low_pe_stocks": low_pe_stocks,
                "deep_drop_stocks": deep_drop_stocks,
                "symbols": symbols,
                "main_pool_symbols": main_pool_symbols,
                "deep_drop_symbols": deep_drop_symbols,
                "sources_by_symbol": sources_by_symbol,
            }

        except Exception as e:
            logger.error(f"[candidate_pool] get_pool 失败：{e}")
            return {
                "error": str(e),
                "date": date,
                "count": 0,
                "dividend_stocks": [],
                "dividend_lowvol_stocks": [],
                "repurchase_stocks": [],
                "lxxd_stocks": [],
                "ljqd_stocks": [],
                "low_pe_stocks": [],
                "deep_drop_stocks": [],
                "symbols": [],
                "main_pool_symbols": [],
                "deep_drop_symbols": [],
            }
