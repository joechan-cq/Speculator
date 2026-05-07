"""
Market Data Tool
行情数据工具 - 提供股票、板块、指数的行情数据查询

基于 src.market_data 模块封装
"""

from typing import Any, Dict, List, Callable
import pandas as pd
import logging

from ..base_tool import BaseTool
from ...market_data import MarketData, Stock

logger = logging.getLogger(__name__)


class MarketDataTool(BaseTool):
    """
    行情数据工具
    
    提供以下功能：
    - 获取股票实时行情
    - 获取 K 线数据
    - 获取股票基本信息
    - 获取板块行情
    - 批量获取行情
    """
    
    name = "market_data"
    description = "获取股票、板块、指数的行情数据，包括实时价格、K 线、成交量等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "quote",
            "获取单个股票实时行情",
            "get_quote",
            {"symbol": "股票代码（如 '600519'）", "use_cache": "是否使用缓存（默认 True）"},
            {"name": "股票名称", "current_price": "当前价格", "change_percent": "涨跌幅", "volume": "成交量", "amount": "成交额"}
        ),
        (
            "kline",
            "获取 K 线数据",
            "get_kline",
            {"symbol": "股票代码", "period": "周期（daily/weekly/monthly）", "days": "天数", "use_cache": "是否使用缓存"},
            {"symbol": "股票代码", "period": "周期", "count": "数据条数", "data": "K 线数据列表"}
        ),
        (
            "info",
            "获取股票基本信息",
            "get_info",
            {"symbol": "股票代码", "use_cache": "是否使用缓存"},
            {"code": "股票代码", "name": "股票名称", "market": "市场", "industry": "行业"}
        ),
        (
            "batch_quote",
            "批量获取行情",
            "get_batch_quote",
            {"symbols": "股票代码列表", "use_cache": "是否使用缓存"},
            {"count": "成功获取的股票数量", "quotes": "行情数据字典"}
        ),
        (
            "sector_quote",
            "获取板块行情",
            "get_sector_quote",
            {"sector_name": "板块名称（如 '沪深A股'）"},
            {"count": "股票数量", "quotes": "板块内股票行情列表"}
        ),
        (
            "summary",
            "获取股票数据摘要（便捷方法）",
            "get_summary",
            {"symbol": "股票代码"},
            {"symbol": "股票代码", "name": "股票名称", "current_price": "当前价格", "change_percent": "涨跌幅"}
        ),
        (
            "market_overview",
            "获取市场概览数据",
            "get_market_overview",
            {},
            {"market_sentiment": "市场情绪", "exchange_rate": "汇率", "global_indices": "全球股指", "commodities": "大宗商品"}
        ),
        (
            "market_sentiment",
            "获取市场情绪指标",
            "get_market_sentiment",
            {},
            {"rise_count": "上涨家数", "fall_count": "下跌家数", "limit_up": "涨停家数", "northbound_flow": "北向资金净流入"}
        ),
        (
            "sector_rank",
            "获取板块排行榜",
            "get_sector_rank",
            {"rank_type": "排行榜类型（rise/fall/fund_flow）", "top_n": "返回前 N 个"},
            {"rank_type": "排行榜类型", "sectors": "板块列表"}
        ),
        (
            "main_force_flow",
            "获取主力资金流向",
            "get_main_force_flow",
            {"target_type": "目标类型（industry/stock）", "symbol": "股票代码或行业名称"},
            {"main_force_net_inflow": "主力净流入", "sectors": "行业资金流列表"}
        ),
        (
            "northbound_flow",
            "获取北向资金数据",
            "get_northbound_flow",
            {"symbol": "股票代码（可选）"},
            {"flow": "净流入", "holdings": "持股数据"}
        ),
        (
            "dragon_tiger_list",
            "获取龙虎榜数据",
            "get_dragon_tiger_list",
            {"symbol": "股票代码"},
            {"buy_seats": "买入席位", "sell_seats": "卖出席位"}
        ),
        (
            "valuation",
            "获取股票估值指标",
            "get_valuation",
            {"symbol": "股票代码"},
            {"pe": "市盈率", "pb": "市净率", "pe_percentile": "PE 历史分位"}
        ),
        (
            "financial_indicators",
            "获取财务指标",
            "get_financial_indicators",
            {"symbol": "股票代码"},
            {"roe": "ROE", "revenue": "营业收入", "net_profit": "净利润"}
        ),
        (
            "global_indices",
            "获取全球股指和大宗商品",
            "get_global_indices",
            {},
            {"us_indices": "美股指数", "commodities": "大宗商品价格", "exchange_rate": "汇率"}
        ),
    ]
    
    def __init__(self, enable_cache: bool = True):
        """
        初始化行情数据工具
        
        Args:
            enable_cache: 是否启用缓存
        """
        self.market_data = MarketData(enable_cache=enable_cache)
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("MarketDataTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_quote": self.get_quote,
            "get_kline": self.get_kline,
            "get_info": self.get_info,
            "get_batch_quote": self.get_batch_quote,
            "get_sector_quote": self.get_sector_quote,
            "get_summary": self.get_summary,
            # 新增方法
            "get_market_overview": self.get_market_overview,
            "get_market_sentiment": self.get_market_sentiment,
            "get_sector_rank": self.get_sector_rank,
            "get_main_force_flow": self.get_main_force_flow,
            "get_northbound_flow": self.get_northbound_flow,
            "get_dragon_tiger_list": self.get_dragon_tiger_list,
            "get_valuation": self.get_valuation,
            "get_financial_indicators": self.get_financial_indicators,
            "get_global_indices": self.get_global_indices,
        }
    
    def get_quote(self, symbol: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        获取单个股票实时行情
        
        Args:
            symbol: 股票代码
            use_cache: 是否使用缓存
        
        Returns:
            行情数据字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            use_cache = use_cache.lower() == 'true' if isinstance(use_cache, str) else use_cache
            
            logger.info(f"获取股票 {symbol} 实时行情...")
            
            stock = Stock(symbol, self.market_data)
            quote = stock.quote(use_cache=use_cache)
            
            result = {
                "symbol": symbol,
                "name": quote.name,
                "current_price": quote.current_price,
                "change_percent": quote.change_percent,
                "change_amount": quote.change_amount,
                "volume": quote.volume,
                "turnover": quote.turnover,
                "high": quote.high,
                "low": quote.low,
                "open": quote.open,
                "prev_close": quote.prev_close,
                "timestamp": quote.timestamp.isoformat() if quote.timestamp else None
            }
            
            logger.info(f"股票 {symbol} 行情获取成功：{quote.current_price} ({quote.change_percent}%)")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 行情失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_kline(
        self,
        symbol: str,
        period: str = "daily",
        days: int = 100,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        获取 K 线数据
        
        Args:
            symbol: 股票代码
            period: K 线周期
            days: 获取天数
            use_cache: 是否使用缓存
        
        Returns:
            K 线数据字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            days = int(days) if isinstance(days, str) else days
            use_cache = use_cache.lower() == 'true' if isinstance(use_cache, str) else use_cache
            
            logger.info(f"获取股票 {symbol} 的 {period} K 线数据（{days} 天）...")
            
            stock = Stock(symbol, self.market_data)
            kline_df = stock.kline(period=period, days=days, use_cache=use_cache)
            
            if kline_df.empty:
                logger.warning(f"股票 {symbol} K 线数据为空")
                return {"symbol": symbol, "period": period, "data": [], "count": 0}
            
            # 转换为字典格式
            kline_data = self._kline_to_dict(kline_df)
            
            result = {
                "symbol": symbol,
                "period": period,
                "data": kline_data,
                "count": len(kline_data),
                "start_date": kline_data[0]["date"] if kline_data else None,
                "end_date": kline_data[-1]["date"] if kline_data else None
            }
            
            logger.info(f"股票 {symbol} K 线获取成功，共 {len(kline_data)} 条")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} K 线失败：{e}")
            return {"error": str(e), "symbol": symbol, "period": period}
    
    def get_info(self, symbol: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        获取股票基本信息
        
        Args:
            symbol: 股票代码
            use_cache: 是否使用缓存
        
        Returns:
            基本信息字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            use_cache = use_cache.lower() == 'true' if isinstance(use_cache, str) else use_cache
            
            logger.info(f"获取股票 {symbol} 基本信息...")
            
            stock = Stock(symbol, self.market_data)
            info = stock.info(use_cache=use_cache)
            
            result = {
                "symbol": symbol,
                "name": info.name,
                "industry": info.industry,
                "area": info.area,
                "market": info.market,
                "list_date": info.list_date,
                "total_shares": info.total_shares,
                "circulating_shares": info.circulating_shares,
                "pe_ratio": info.pe_ratio,
                "pb_ratio": info.pb_ratio
            }
            
            logger.info(f"股票 {symbol} 基本信息获取成功：{info.name} - {info.industry}")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 基本信息失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_batch_quote(
        self,
        symbols: List[str],
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        批量获取行情
        
        Args:
            symbols: 股票代码列表
            use_cache: 是否使用缓存
        
        Returns:
            行情数据字典
        """
        try:
            logger.info(f"批量获取 {len(symbols)} 只股票的行情...")
            
            result = {}
            for symbol in symbols:
                try:
                    quote_result = self.get_quote(symbol, use_cache)
                    if "error" not in quote_result:
                        result[symbol] = quote_result
                except Exception as e:
                    logger.warning(f"获取 {symbol} 行情失败：{e}")
            
            logger.info(f"批量获取成功，共 {len(result)} 只股票")
            return {
                "count": len(result),
                "quotes": result
            }
            
        except Exception as e:
            logger.error(f"批量获取行情失败：{e}")
            return {"error": str(e)}
    
    def get_sector_quote(self, sector_name: str) -> Dict[str, Any]:
        """
        获取板块行情
        
        Args:
            sector_name: 板块名称
        
        Returns:
            板块行情字典
        """
        try:
            logger.info(f"获取板块 {sector_name} 行情...")
            
            # 使用 IndustryDataService
            from ...market_data import get_industry_service
            industry_service = get_industry_service()
            
            quote_df = industry_service.get_industry_quote(sector_name)
            
            if quote_df.empty:
                logger.warning(f"板块 {sector_name} 行情数据为空")
                return {"error": f"未找到板块 {sector_name} 的数据", "sector_name": sector_name}
            
            # 转换为字典
            if len(quote_df) > 0:
                row = quote_df.iloc[0]
                result = {
                    "sector_name": sector_name,
                    "latest_price": float(row.get("最新价", 0)),
                    "change_percent": float(row.get("涨跌幅", 0)),
                    "change_amount": float(row.get("涨跌额", 0)),
                    "volume": float(row.get("成交量", 0)),
                    "turnover": float(row.get("成交额", 0)),
                    "rise_count": int(row.get("上涨家数", 0)) if "上涨家数" in row else 0,
                    "fall_count": int(row.get("下跌家数", 0)) if "下跌家数" in row else 0,
                }
            else:
                result = {"error": "数据格式异常"}
            
            logger.info(f"板块 {sector_name} 行情获取成功：{result.get('change_percent', 0):.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"获取板块 {sector_name} 行情失败：{e}")
            return {"error": str(e), "sector_name": sector_name}
    
    def _kline_to_dict(self, kline_df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        将 K 线 DataFrame 转换为字典列表
        
        Args:
            kline_df: K 线 DataFrame
        
        Returns:
            字典列表
        """
        try:
            kline_data = []
            
            for index, row in kline_df.iterrows():
                bar = {
                    "date": index.strftime("%Y-%m-%d") if hasattr(index, 'strftime') else str(index),
                    "open": float(row.get("open", 0)),
                    "high": float(row.get("high", 0)),
                    "low": float(row.get("low", 0)),
                    "close": float(row.get("close", 0)),
                    "volume": float(row.get("volume", 0)),
                    "amount": float(row.get("amount", 0)) if "amount" in row else 0,
                    "change": float(row.get("change", 0)) if "change" in row else 0,
                    "change_percent": float(row.get("pct_change", 0)) if "pct_change" in row else 0,
                }
                kline_data.append(bar)
            
            return kline_data
            
        except Exception as e:
            logger.error(f"K 线数据转换失败：{e}")
            return []
    
    def get_summary(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票数据摘要（便捷方法）
        
        Args:
            symbol: 股票代码
        
        Returns:
            数据摘要
        """
        try:
            logger.info(f"获取股票 {symbol} 数据摘要...")
            
            # 获取行情
            quote_result = self.get_quote(symbol)
            
            # 获取基本信息
            info_result = self.get_info(symbol)
            
            # 获取 K 线（最近 30 天）
            kline_result = self.get_kline(symbol, period="daily", days=30)
            
            summary = {
                "symbol": symbol,
                "quote": quote_result,
                "info": info_result,
                "kline_summary": {
                    "count": kline_result.get("count", 0),
                    "start_date": kline_result.get("start_date"),
                    "end_date": kline_result.get("end_date"),
                    "latest_close": kline_result["data"][-1]["close"] if kline_result.get("data") else 0,
                    "price_change": self._calculate_price_change(kline_result.get("data", []))
                }
            }
            
            logger.info(f"股票 {symbol} 数据摘要获取成功")
            return summary
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 数据摘要失败：{e}")
            return {"error": str(e)}
    
    def _calculate_price_change(self, kline_data: List[Dict]) -> float:
        """
        计算价格变化
        
        Args:
            kline_data: K 线数据
        
        Returns:
            价格变化百分比
        """
        if not kline_data or len(kline_data) < 2:
            return 0.0
        
        first_close = kline_data[0]["close"]
        last_close = kline_data[-1]["close"]
        
        if first_close == 0:
            return 0.0
        
        return ((last_close - first_close) / first_close) * 100
    
    # ============== 新增工具方法实现 ==============
    
    def get_market_overview(self) -> Dict[str, Any]:
        """获取市场概览数据"""
        try:
            from ...market_data import get_market_overview
            result = get_market_overview()
            
            logger.info("市场概览数据获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取市场概览失败：{e}")
            return {"error": str(e)}
    
    def get_market_sentiment(self) -> Dict[str, Any]:
        """获取市场情绪指标"""
        try:
            from ...market_data import get_market_sentiment
            
            result = get_market_sentiment()
            
            logger.info(f"市场情绪获取成功：{result.get('sentiment', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取市场情绪失败：{e}")
            return {"error": str(e)}
    
    def get_sector_rank(self, rank_type: str = "rise", top_n: int = 10) -> Dict[str, Any]:
        """获取板块排行榜"""
        try:
            from ...market_data import get_industry_service
            
            industry_service = get_industry_service()
            
            # 获取行业排行榜
            rank_df = industry_service.get_industry_rank(rank_type=rank_type)
            
            if rank_df.empty:
                return {"error": "板块排行榜数据为空"}
            
            # 取前 N 个
            rank_df = rank_df.head(top_n)
            
            # 转换为字典
            sectors = []
            for _, row in rank_df.iterrows():
                sector = {
                    "name": row.get("板块名称", row.get("板块", "")),
                    "change_percent": float(row.get("涨跌幅", 0)),
                    "change_amount": float(row.get("涨跌额", 0)),
                    "latest_price": float(row.get("最新价", 0)),
                }
                sectors.append(sector)
            
            result = {
                "rank_type": rank_type,
                "top_n": top_n,
                "sectors": sectors,
            }
            
            logger.info(f"板块排行榜获取成功，共 {len(sectors)} 个板块")
            return result
            
        except Exception as e:
            logger.error(f"获取板块排行榜失败：{e}")
            return {"error": str(e)}
    
    def get_main_force_flow(self, target_type: str = "industry", symbol: str = "") -> Dict[str, Any]:
        """获取主力资金流向"""
        try:
            from ...market_data import get_capital_flow_service, get_industry_service
            
            capital_flow_service = get_capital_flow_service()
            industry_service = get_industry_service()
            
            if target_type == "stock" and symbol:
                # 个股资金流
                flow_df = capital_flow_service.get_stock_fund_flow(symbol)
                
                if flow_df.empty:
                    return {"error": f"未找到股票 {symbol} 的资金流数据，AKShare 接口可能暂不可用"}
                
                # 安全获取数据，处理列名不存在的情况
                latest = flow_df.iloc[0] if len(flow_df) > 0 else None
                if latest is None:
                    return {"error": f"股票 {symbol} 资金流数据为空"}
                
                result = {
                    "target_type": "stock",
                    "symbol": symbol,
                    "main_force_net_inflow": float(latest.get("主力净流入", 0)),
                    "super_large_net_inflow": float(latest.get("超大单净流入", 0)),
                    "large_net_inflow": float(latest.get("大单净流入", 0)),
                }
            
            elif target_type == "industry":
                # 行业资金流
                flow_rank_df = industry_service.get_industry_fund_flow_rank()
                
                if flow_rank_df.empty:
                    return {"error": "行业资金流数据为空"}
                
                # 转换为字典
                sectors = []
                for _, row in flow_rank_df.iterrows():
                    sector = {
                        "name": row.get("行业名称", row.get("板块名称", "")),
                        "main_force_net_inflow": float(row.get("主力净流入", 0)),
                    }
                    sectors.append(sector)
                
                result = {
                    "target_type": "industry",
                    "sectors": sectors,
                }
            else:
                return {"error": "参数错误"}
            
            logger.info(f"主力资金流向获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取主力资金流向失败：{e}")
            return {"error": str(e)}
    
    def get_northbound_flow(self, symbol: str = "") -> Dict[str, Any]:
        """获取北向资金数据"""
        try:
            from ...market_data import get_capital_flow_service
            
            capital_flow_service = get_capital_flow_service()
            
            if symbol:
                # 北向资金持股
                holdings_df = capital_flow_service.get_northbound_flow(symbol)
                
                if holdings_df.empty:
                    return {"error": f"未找到股票 {symbol} 的北向资金数据"}
                
                latest = holdings_df.iloc[0]
                result = {
                    "symbol": symbol,
                    "holdings": {
                        "share_count": float(latest.get("持股数量", 0)),
                        "share_ratio": float(latest.get("持股比例", 0)),
                        "market_value": float(latest.get("持股市值", 0)),
                    }
                }
            else:
                # 北向资金总体净流入
                daily_flow_df = capital_flow_service.get_northbound_flow_daily()
                
                if daily_flow_df.empty:
                    return {"error": "北向资金日度数据为空"}
                
                latest = daily_flow_df.iloc[0]
                result = {
                    "total_flow": {
                        "net_inflow": float(latest.get("北向资金净流入", 0)) / 100000000,  # 转换为亿
                        "shanghai_inflow": float(latest.get("沪股通净流入", 0)) / 100000000,
                        "shenzhen_inflow": float(latest.get("深股通净流入", 0)) / 100000000,
                    }
                }
            
            logger.info(f"北向资金数据获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取北向资金数据失败：{e}")
            return {"error": str(e)}
    
    def get_dragon_tiger_list(self, symbol: str) -> Dict[str, Any]:
        """获取龙虎榜数据"""
        try:
            from ...market_data import get_dragon_tiger_list
            
            dtb_df = get_dragon_tiger_list(symbol)
            
            if dtb_df.empty:
                return {"error": f"未找到股票 {symbol} 的龙虎榜数据"}
            
            # 提取买入席位和卖出席位
            buy_seats = []
            sell_seats = []
            
            # 根据实际数据结构调整
            for _, row in dtb_df.iterrows():
                if "买入营业部" in row:
                    buy_seats.append({
                        "seat_name": row.get("买入营业部", ""),
                        "buy_amount": float(row.get("买入金额", 0)),
                    })
                if "卖出营业部" in row:
                    sell_seats.append({
                        "seat_name": row.get("卖出营业部", ""),
                        "sell_amount": float(row.get("卖出金额", 0)),
                    })
            
            result = {
                "symbol": symbol,
                "buy_seats": buy_seats[:5],  # 前 5 大买入
                "sell_seats": sell_seats[:5],  # 前 5 大卖出
            }
            
            logger.info(f"龙虎榜数据获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取龙虎榜数据失败：{e}")
            return {"error": str(e)}
    
    def get_valuation(self, symbol: str) -> Dict[str, Any]:
        """获取股票估值指标"""
        try:
            from ...market_data import get_valuation
            
            valuation = get_valuation(symbol)
            
            if not valuation:
                return {"error": f"未找到股票 {symbol} 的估值数据"}
            
            logger.info(f"股票 {symbol} 估值获取成功：PE={valuation.get('pe', 0)}")
            return valuation
            
        except Exception as e:
            logger.error(f"获取股票估值失败：{e}")
            return {"error": str(e)}
    
    def get_financial_indicators(self, symbol: str) -> Dict[str, Any]:
        """获取财务指标"""
        try:
            from ...market_data import get_financial_indicators
            
            indicators_df = get_financial_indicators(symbol)
            
            if indicators_df.empty:
                return {"error": f"未找到股票 {symbol} 的财务指标数据，AKShare 接口可能暂不可用"}
            
            # 安全获取最新数据
            if len(indicators_df) == 0:
                return {"error": f"股票 {symbol} 财务指标数据为空"}
            
            latest = indicators_df.iloc[0]
            
            # 安全提取指标，处理列名不存在的情况
            result = {
                "symbol": symbol,
                "indicators": {
                    "roe": float(latest.get("净资产收益率", 0) or 0),
                    "revenue": float(latest.get("营业总收入", 0) or 0),
                    "net_profit": float(latest.get("净利润", 0) or 0),
                    "gross_margin": float(latest.get("销售毛利率", 0) or 0),
                    "debt_ratio": float(latest.get("资产负债率", 0) or 0),
                }
            }
            
            logger.info(f"股票 {symbol} 财务指标获取成功")
            return result
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取财务指标失败：{error_msg}")
            return {"error": f"获取财务指标失败：{error_msg}"}
    
    def get_global_indices(self) -> Dict[str, Any]:
        """获取全球股指和大宗商品价格"""
        try:
            from ...market_data import get_global_indices, get_commodity_prices, get_exchange_rate
            
            # 获取全球股指
            global_indices_df = get_global_indices()
            
            # 获取大宗商品价格
            commodities = get_commodity_prices()
            
            # 获取汇率
            exchange_rate = get_exchange_rate()
            
            result = {
                "global_indices": global_indices_df.to_dict(orient="records") if not global_indices_df.empty else [],
                "commodities": commodities,
                "exchange_rate": exchange_rate,
            }
            
            logger.info(f"全球股指和大宗商品数据获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取全球股指和大宗商品失败：{e}")
            return {"error": str(e)}
