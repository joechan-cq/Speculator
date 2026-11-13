"""Candidate Pool Tool
候选池工具 - 生成 7.1 选股信号判定的每日候选股列表（≤ 100 只）

三源合并去重：
- 中证红利成分股 top 40（000922）—— 高股息候选（s_div 主力源），短持策略核心
- 股票回购实施中金额 top 30 —— 管理层信心，跟价值风格一致
- 连续下跌股 top 30（stock_rank_lxxd_ths）—— 近似 RSI 超卖，命中 7.1 `s_rsi` 信号
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import akshare as ak
import pandas as pd

from ..base_tool import BaseTool

from src.monitor.logger import agent_logger as logger


class CandidatePoolTool(BaseTool):
    """
    候选池工具

    子工具：
    - get: 获取当日候选池（≤100 只，红利 + 回购 + 连跌 合并去重）
    """

    name = "candidate_pool"
    description = (
        "生成 7.1 选股信号判定的每日候选股列表（≤ 65 只）："
        "龙虎榜机构净买 top 30 + 股票回购 top 15 + 连续下跌 top 20，合并去重。"
        "优先用 strategy_scan 一键执行；本工具用于 fallback 场景。"
    )

    tools = [
        (
            "get",
            "获取候选池：中证红利 top N + 回购 top M + 连续下跌 top K，合并去重",
            "get_pool",
            {
                "dividend_n": {
                    "type": "integer",
                    "description": "中证红利（000922）成分股取几只（高股息候选，短持策略主力源）",
                    "default": 40,
                },
                "repurchase_n": {
                    "type": "integer",
                    "description": "股票回购实施中取几只（按已回购金额降序）",
                    "default": 30,
                },
                "lxxd_n": {
                    "type": "integer",
                    "description": "连续下跌股取几只（近似 RSI 超卖，命中 7.1 s_rsi 信号）",
                    "default": 30,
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
                "repurchase_stocks": "回购候选（symbol/name/repurchased_yuan/progress）",
                "lxxd_stocks": "连续下跌候选（symbol/name/decline_days/decline_pct/industry）",
                "symbols": "去重合并后的股票代码列表（供下游逐只做信号判定）",
                "sources_by_symbol": "{symbol: [sources]} — 每只命中的来源列表（dividend/repurchase/lxxd），可同时在多源命中",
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
    # 主入口
    # ------------------------------------------------------------

    def get_pool(
        self,
        dividend_n: int = 40,
        repurchase_n: int = 30,
        lxxd_n: int = 30,
        date: str = "",
        lookback_days: int = 10,  # 保留兼容性
    ) -> Dict[str, Any]:
        """获取候选池：中证红利 + 回购 + 连续下跌，合并去重。"""
        try:
            end_date = date if date else datetime.now().strftime("%Y%m%d")

            div_stocks = self._get_dividend_top(n=dividend_n)
            rep_stocks = self._get_repurchase_top(n=repurchase_n)
            lxxd_stocks = self._get_lxxd_top(n=lxxd_n)

            # 合并去重（顺序：高股息 → 回购 → 连续下跌）+ 记录来源
            seen = set()
            symbols: List[str] = []
            sources_by_symbol: Dict[str, List[str]] = {}
            for src_name, stocks in (
                ("dividend", div_stocks),
                ("repurchase", rep_stocks),
                ("lxxd", lxxd_stocks),
            ):
                for r in stocks:
                    sym = r.get("symbol")
                    if not sym:
                        continue
                    if sym not in seen:
                        seen.add(sym)
                        symbols.append(sym)
                    sources_by_symbol.setdefault(sym, []).append(src_name)

            logger.debug(
                f"[candidate_pool] 红利 {len(div_stocks)} + 回购 {len(rep_stocks)}"
                f" + 连跌 {len(lxxd_stocks)} → 去重 {len(symbols)}（截止 {end_date}）"
            )
            return {
                "date": end_date,
                "count": len(symbols),
                "dividend_stocks": div_stocks,
                "repurchase_stocks": rep_stocks,
                "lxxd_stocks": lxxd_stocks,
                "symbols": symbols,
                "sources_by_symbol": sources_by_symbol,
            }

        except Exception as e:
            logger.error(f"[candidate_pool] get_pool 失败：{e}")
            return {
                "error": str(e),
                "date": date,
                "count": 0,
                "dividend_stocks": [],
                "repurchase_stocks": [],
                "lxxd_stocks": [],
                "symbols": [],
            }
