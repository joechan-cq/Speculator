"""
Longhu (龙虎榜) Data Service
龙虎榜数据服务 - 提供日榜、个股上榜明细、机构席位成交明细

基于 AKShare 封装：
- stock_lhb_detail_em: 全市场日榜
- stock_lhb_stock_detail_em: 个股龙虎榜明细
- stock_lhb_jgmx_sina: 机构席位成交明细（新浪）
"""

import math
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import akshare as ak

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _n_days_ago(days: int) -> str:
    return (datetime.now() - timedelta(days=days)).strftime("%Y%m%d")


def _sanitize_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """去掉 NaN 字段并将日期列统一转字符串。"""
    cleaned: List[Dict[str, Any]] = []
    for row in records:
        item: Dict[str, Any] = {}
        for k, v in row.items():
            if isinstance(v, float):
                if math.isnan(v):
                    continue
                item[k] = v
                continue
            strftime = getattr(v, "strftime", None)
            item[k] = strftime("%Y-%m-%d") if callable(strftime) else v
        cleaned.append(item)
    return cleaned


class LonghuDataService:
    """龙虎榜数据服务"""

    def get_daily_board(
        self,
        date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取指定日期（或日期区间）的全市场龙虎榜。

        Args:
            date: 起始日期（YYYYMMDD），默认今日
            end_date: 结束日期（YYYYMMDD），默认与 date 相同

        Returns:
            龙虎榜列表，字段示例：
                代码 / 名称 / 上榜日 / 解读 / 收盘价 / 涨跌幅
                龙虎榜净买额 / 龙虎榜买入额 / 龙虎榜卖出额
                市场总成交额 / 上榜后 1日/2日/5日/10日涨跌幅
        """
        start = date or _today()
        end = end_date or start
        try:
            df = ak.stock_lhb_detail_em(start_date=start, end_date=end)
        except TypeError:
            # akshare 在无数据时内部会做 NoneType 下标访问，抛 TypeError
            logger.debug(f"{start}~{end} 龙虎榜无数据（akshare 空返回）")
            return []
        except Exception as e:
            logger.error(f"获取龙虎榜日榜失败：{e}")
            return []
        if df is None or df.empty:
            logger.debug(f"{start}~{end} 龙虎榜为空")
            return []
        result = _sanitize_records(df.to_dict(orient="records"))
        logger.debug(f"龙虎榜日榜 {start}~{end}，共 {len(result)} 条")
        return result

    def get_stock_detail(
        self,
        symbol: str,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        获取单股近 N 日的龙虎榜明细（含买卖席位）。

        实现要点：
        - akshare `stock_lhb_stock_detail_em` 要求传入个股**实际上榜的日期**，
          直接传当日会 NoneType 报错；
        - 先用 `stock_lhb_stock_detail_date_em` 拿到该股所有有效上榜日期，
          过滤出近 N 天窗口内的日期后，再逐日 + 买卖方向拉明细。

        Args:
            symbol: 股票代码（如 "000063"）
            days: 回溯天数，默认 30

        Returns:
            龙虎榜明细列表；每条记录包含席位明细
            （字段：交易营业部名称、买入金额、卖出金额、净额、买入占总成交比 等）
            每条额外附加：_date（上榜日 YYYY-MM-DD）、_flag（买入/卖出）
        """
        start_bound = _n_days_ago(max(days, 1))
        end_bound = _today()
        try:
            date_df = ak.stock_lhb_stock_detail_date_em(symbol=symbol)
            if date_df is None or date_df.empty:
                logger.debug(f"个股 {symbol} 近期无龙虎榜记录")
                return []

            valid_dates: List[str] = []
            for raw in date_df["交易日"].tolist():
                d = str(raw).replace("-", "")[:8]
                if start_bound <= d <= end_bound:
                    valid_dates.append(d)

            if not valid_dates:
                logger.debug(f"个股 {symbol} 近 {days} 日无龙虎榜记录")
                return []

            result: List[Dict[str, Any]] = []
            for d in valid_dates:
                for flag in ("买入", "卖出"):
                    try:
                        df = ak.stock_lhb_stock_detail_em(
                            symbol=symbol, date=d, flag=flag
                        )
                    except Exception as e:
                        logger.debug(f"{symbol} {d} {flag} 拉取失败：{e}")
                        continue
                    if df is None or df.empty:
                        continue
                    rows = _sanitize_records(df.to_dict(orient="records"))
                    for row in rows:
                        row["_date"] = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                        row["_flag"] = flag
                    result.extend(rows)

            logger.debug(f"个股 {symbol} 近 {days} 日龙虎榜明细共 {len(result)} 条（{len(valid_dates)} 个上榜日）")
            return result
        except Exception as e:
            logger.error(f"获取个股 {symbol} 龙虎榜明细失败：{e}")
            return []

    def get_institutional_seats(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取机构席位成交明细（新浪数据）。

        Args:
            start_date: 起始日期（YYYYMMDD），默认近 7 天
            end_date: 结束日期（YYYYMMDD），默认今日

        Returns:
            机构席位买卖明细列表，字段示例：
                股票代码 / 股票简称 / 涨跌幅 / 收盘价
                买方机构数 / 卖方机构数 / 机构买入总额 / 机构卖出总额
                机构净买额 / 上榜日期
        """
        start = start_date or _n_days_ago(7)
        end = end_date or _today()
        try:
            df = ak.stock_lhb_jgmx_sina()
            if df is None or df.empty:
                logger.warning("机构席位明细返回为空")
                return []
            # 新浪该接口默认返回近期明细，按日期字段本地过滤
            records = df.to_dict(orient="records")
            filtered: List[Dict[str, Any]] = []
            for row in records:
                date_val = None
                for key in ("上榜日期", "交易日期", "日期"):
                    if key in row and row[key] is not None:
                        date_val = str(row[key]).replace("-", "")
                        break
                if date_val is None or start <= date_val[:8] <= end:
                    filtered.append(row)
            result = _sanitize_records(filtered)
            logger.debug(f"机构席位明细 {start}~{end}，共 {len(result)} 条")
            return result
        except Exception as e:
            logger.error(f"获取机构席位明细失败：{e}")
            return []
