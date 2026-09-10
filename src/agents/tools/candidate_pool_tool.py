"""Candidate Pool Tool
候选池工具 - 生成 8.1 打分表的每日候选股列表（≤20 只）

**当前版本**：仅使用龙虎榜"机构净买额"top N 作为候选源。
- 选它的理由：数据源稳定（akshare 新浪）、100% 日轮动、天然对齐 v8 打分表第二 alpha 源
- 未来可扩展：PE 3 年分位最低 top N（需要全市场 PE 快照/cache）
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import pandas as pd

from ..base_tool import BaseTool
from ...market_data.longhu_data import LonghuDataService

from src.monitor.logger import agent_logger as logger


class CandidatePoolTool(BaseTool):
    """
    候选池工具

    子工具：
    - get: 获取当日候选池（≤20 只，龙虎榜机构净买额 top）
    """

    name = "candidate_pool"
    description = (
        "生成 8.1 打分表的每日候选股列表：从龙虎榜 "
        "机构净买额 top 20 作为候选池，供后续打分筛选。"
    )

    tools = [
        (
            "get",
            "获取候选池：近 7 日龙虎榜机构净买额降序 top n（默认 20 只）",
            "get_pool",
            {
                "n": {
                    "type": "integer",
                    "description": "候选池大小",
                    "default": 20,
                },
                "date": {
                    "type": "string",
                    "description": "查询截止日期 YYYYMMDD，默认今天。龙虎榜数据窗口 = [date - 10, date]",
                    "default": "",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "回溯天数（自然日）",
                    "default": 10,
                },
            },
            {
                "date": "查询截止日期",
                "count": "候选股数量",
                "data": "候选列表（每条含 symbol/name/net_buy_yuan），按机构净买额降序",
                "symbols": "候选股代码列表（供下游遍历打分）",
            },
        ),
    ]

    def _initialize(self):
        self.longhu_service = LonghuDataService()

    def get_pool(
        self,
        n: int = 20,
        date: str = "",
        lookback_days: int = 10,
    ) -> Dict[str, Any]:
        """近 lookback_days 日龙虎榜"机构净买额"降序取 top n。"""
        try:
            end_date = date if date else datetime.now().strftime("%Y%m%d")
            start_date = (
                datetime.strptime(end_date, "%Y%m%d") - timedelta(days=lookback_days)
            ).strftime("%Y%m%d")

            data = self.longhu_service.get_institutional_seats(
                start_date=start_date, end_date=end_date,
            )
            if not data:
                logger.info(f"[candidate_pool] {start_date}-{end_date} 无龙虎榜机构席位数据")
                return {"date": end_date, "count": 0, "data": [], "symbols": []}

            df = pd.DataFrame(data)

            # 兼容多种字段名（akshare 新浪返回列名）
            symbol_col = next(
                (c for c in df.columns if c in ("股票代码", "代码", "symbol")), None,
            )
            name_col = next(
                (c for c in df.columns if c in ("股票名称", "股票简称", "名称", "name")), None,
            )

            # 计算机构净买额：优先用现成的"净买额"字段，否则用"买入额 - 卖出额"
            net_buy_col = next(
                (c for c in df.columns if "机构净买" in c or "净买额" in c),
                None,
            )
            if net_buy_col is None:
                buy_col = next((c for c in df.columns if "买入额" in c), None)
                sell_col = next((c for c in df.columns if "卖出额" in c), None)
                if buy_col is None or sell_col is None:
                    logger.warning(
                        f"[candidate_pool] 找不到机构买卖额字段，实际 cols={list(df.columns)}"
                    )
                    return {"date": end_date, "count": 0, "data": [], "symbols": []}
                df[buy_col] = pd.to_numeric(df[buy_col], errors="coerce").fillna(0)
                df[sell_col] = pd.to_numeric(df[sell_col], errors="coerce").fillna(0)
                df["_net_buy"] = df[buy_col] - df[sell_col]
                net_buy_col = "_net_buy"
            else:
                df[net_buy_col] = pd.to_numeric(df[net_buy_col], errors="coerce")

            # 只留净买入为正
            df = df[df[net_buy_col] > 0]
            if df.empty:
                return {"date": end_date, "count": 0, "data": [], "symbols": []}

            # 同一股票近 7 天可能多次上榜——按股票 group sum 机构净买额，再排序
            if symbol_col:
                agg_col_map = {net_buy_col: "sum"}
                if name_col:
                    agg_col_map[name_col] = "first"
                grouped = df.groupby(symbol_col, as_index=False).agg(agg_col_map)
                grouped = grouped.sort_values(net_buy_col, ascending=False).head(n)
            else:
                grouped = df.sort_values(net_buy_col, ascending=False).head(n)

            # 标准化返回
            out: List[Dict[str, Any]] = []
            symbols: List[str] = []
            for _, row in grouped.iterrows():
                sym = str(row[symbol_col]).zfill(6) if symbol_col else ""
                out.append({
                    "symbol": sym,
                    "name": str(row[name_col]) if name_col else "",
                    "net_buy_yuan": float(row[net_buy_col]),
                })
                if sym:
                    symbols.append(sym)

            logger.debug(f"[candidate_pool] 返回 {len(out)} 只候选（截止 {end_date}）")
            return {
                "date": end_date,
                "count": len(out),
                "data": out,
                "symbols": symbols,
            }

        except Exception as e:
            logger.error(f"[candidate_pool] get_pool 失败：{e}")
            return {"error": str(e), "date": date, "count": 0, "data": [], "symbols": []}
