"""Candidate Pool Tool
候选池工具 - 生成 8.1 打分表的每日候选股列表（≤ 40 只）

**v10 版**：多源合并
- 龙虎榜机构净买 top 20 —— 事件驱动 + 机构关注
- 股票回购实施中金额 top 10 —— 管理层信心信号
- 连续下跌股 top 10（stock_rank_lxxd_ths）—— 近似 RSI 超卖，命中 8.1 RSI 加分
- 合并去重后 ≤ 40 只

未来可扩展：股东户数变化 / 沪深港通持股变化 等
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List

import akshare as ak
import pandas as pd

from ..base_tool import BaseTool
from ...market_data.longhu_data import LonghuDataService

from src.monitor.logger import agent_logger as logger


class CandidatePoolTool(BaseTool):
    """
    候选池工具

    子工具：
    - get: 获取当日候选池（≤30 只，龙虎榜 top 20 + 回购 top 10 合并去重）
    """

    name = "candidate_pool"
    description = (
        "生成 8.1 打分表的每日候选股列表（≤ 40 只）："
        "龙虎榜机构净买 top 20 + 股票回购实施中 top 10 + 连续下跌股 top 10，合并去重"
    )

    tools = [
        (
            "get",
            "获取候选池：龙虎榜机构净买 top N + 股票回购实施中 top M + 连续下跌股 top K，合并去重",
            "get_pool",
            {
                "institutional_n": {
                    "type": "integer",
                    "description": "龙虎榜机构净买入取几只",
                    "default": 30,
                },
                "repurchase_n": {
                    "type": "integer",
                    "description": "股票回购实施中取几只（按已回购金额降序）",
                    "default": 15,
                },
                "lxxd_n": {
                    "type": "integer",
                    "description": "连续下跌股取几只（近似 RSI 超卖，命中 8.1 s_rsi 信号）",
                    "default": 20,
                },
                "date": {
                    "type": "string",
                    "description": "查询截止日期 YYYYMMDD，默认今天。龙虎榜数据窗口 = [date - lookback_days, date]",
                    "default": "",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "龙虎榜回溯天数（自然日）",
                    "default": 10,
                },
            },
            {
                "date": "查询截止日期",
                "count": "去重后候选股数量",
                "institutional_stocks": "龙虎榜候选（symbol/name/net_buy_yuan）",
                "repurchase_stocks": "回购候选（symbol/name/repurchased_yuan/progress）",
                "lxxd_stocks": "连续下跌候选（symbol/name/decline_days/decline_pct/industry）",
                "symbols": "去重合并后的股票代码列表（供下游遍历打分）",
            },
        ),
    ]

    def _initialize(self):
        self.longhu_service = LonghuDataService()

    # ------------------------------------------------------------
    # 龙虎榜机构净买入 top N
    # ------------------------------------------------------------

    def _get_institutional_top(
        self,
        n: int,
        date: str,
        lookback_days: int,
    ) -> List[Dict[str, Any]]:
        """近 lookback_days 日龙虎榜"机构净买额"降序取 top n。"""
        end_date = date if date else datetime.now().strftime("%Y%m%d")
        start_date = (
            datetime.strptime(end_date, "%Y%m%d") - timedelta(days=lookback_days)
        ).strftime("%Y%m%d")

        data = self.longhu_service.get_institutional_seats(
            start_date=start_date, end_date=end_date,
        )
        if not data:
            logger.info(f"[candidate_pool] {start_date}-{end_date} 无龙虎榜机构席位数据")
            return []

        df = pd.DataFrame(data)
        symbol_col = next(
            (c for c in df.columns if c in ("股票代码", "代码", "symbol")), None,
        )
        name_col = next(
            (c for c in df.columns if c in ("股票名称", "股票简称", "名称", "name")), None,
        )

        # 计算机构净买额
        net_buy_col = next(
            (c for c in df.columns if "机构净买" in c or "净买额" in c),
            None,
        )
        if net_buy_col is None:
            buy_col = next((c for c in df.columns if "买入额" in c), None)
            sell_col = next((c for c in df.columns if "卖出额" in c), None)
            if buy_col is None or sell_col is None:
                logger.warning(f"[candidate_pool] 找不到机构买卖额字段，cols={list(df.columns)}")
                return []
            df[buy_col] = pd.to_numeric(df[buy_col], errors="coerce").fillna(0)
            df[sell_col] = pd.to_numeric(df[sell_col], errors="coerce").fillna(0)
            df["_net_buy"] = df[buy_col] - df[sell_col]
            net_buy_col = "_net_buy"
        else:
            df[net_buy_col] = pd.to_numeric(df[net_buy_col], errors="coerce")

        df = df[df[net_buy_col] > 0]
        if df.empty:
            return []

        # 同一股票近期可能多次上榜，group sum
        if symbol_col:
            agg = {net_buy_col: "sum"}
            if name_col:
                agg[name_col] = "first"
            grouped = df.groupby(symbol_col, as_index=False).agg(agg)
            grouped = grouped.sort_values(net_buy_col, ascending=False).head(n)
        else:
            grouped = df.sort_values(net_buy_col, ascending=False).head(n)

        out = []
        for _, row in grouped.iterrows():
            sym = str(row[symbol_col]).zfill(6) if symbol_col else ""
            out.append({
                "symbol": sym,
                "name": str(row[name_col]) if name_col else "",
                "net_buy_yuan": float(row[net_buy_col]),
            })
        return out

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
    # 主入口
    # ------------------------------------------------------------

    def get_pool(
        self,
        institutional_n: int = 30,
        repurchase_n: int = 15,
        lxxd_n: int = 20,
        date: str = "",
        lookback_days: int = 10,
    ) -> Dict[str, Any]:
        """获取候选池：龙虎榜 top + 回购 top + 连续下跌 top，合并去重返回。"""
        try:
            end_date = date if date else datetime.now().strftime("%Y%m%d")

            inst_stocks = self._get_institutional_top(
                n=institutional_n, date=end_date, lookback_days=lookback_days,
            )
            rep_stocks = self._get_repurchase_top(n=repurchase_n)
            lxxd_stocks = self._get_lxxd_top(n=lxxd_n)

            # 合并去重（顺序：龙虎榜 → 回购 → 连续下跌）
            seen = set()
            symbols: List[str] = []
            for r in inst_stocks + rep_stocks + lxxd_stocks:
                sym = r.get("symbol")
                if sym and sym not in seen:
                    seen.add(sym)
                    symbols.append(sym)

            logger.debug(
                f"[candidate_pool] 龙虎榜 {len(inst_stocks)} + 回购 {len(rep_stocks)}"
                f" + 连续下跌 {len(lxxd_stocks)} → 去重 {len(symbols)}（截止 {end_date}）"
            )
            return {
                "date": end_date,
                "count": len(symbols),
                "institutional_stocks": inst_stocks,
                "repurchase_stocks": rep_stocks,
                "lxxd_stocks": lxxd_stocks,
                "symbols": symbols,
            }

        except Exception as e:
            logger.error(f"[candidate_pool] get_pool 失败：{e}")
            return {
                "error": str(e),
                "date": date,
                "count": 0,
                "institutional_stocks": [],
                "repurchase_stocks": [],
                "lxxd_stocks": [],
                "symbols": [],
            }
