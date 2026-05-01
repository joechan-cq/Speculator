"""
Capital Flow Service
资金流向服务 - 提供主力资金、北向资金、龙虎榜等数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class CapitalFlowService:
    """资金流向服务"""
    
    def __init__(self):
        """初始化资金流向服务"""
        pass
    
    def get_stock_fund_flow(self, symbol: str) -> pd.DataFrame:
        """
        获取个股资金流向
        
        Args:
            symbol: 股票代码
        
        Returns:
            资金流 DataFrame
            
        数据字段示例:
            - 主力净流入
            - 超大单流入
            - 大单流入
            - 中单流入
            - 小单流入
        """
        try:
            df = ak.stock_fund_flow_individual(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 资金流数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取股票 {symbol} 资金流成功")
            return df
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取股票 {symbol} 资金流失败：{error_msg}")
            
            # 提供更友好的错误提示
            if "接口" in error_msg or "访问" in error_msg:
                logger.warning(f"AKShare 接口暂时不可用，请稍后重试")
            elif "代码" in error_msg or "symbol" in error_msg:
                logger.warning(f"股票代码 {symbol} 可能无效或已退市")
            
            return pd.DataFrame()
    
    def get_main_force_flow(self, symbol: str) -> Dict[str, Any]:
        """
        获取主力资金流向摘要
        
        Args:
            symbol: 股票代码
        
        Returns:
            主力资金流字典
        """
        try:
            df = self.get_stock_fund_flow(symbol)
            
            if df.empty:
                return {}
            
            # 获取最新数据
            latest = df.iloc[0]
            
            result = {
                "main_force_net_inflow": float(latest.get("主力净流入", 0)),
                "super_large_net_inflow": float(latest.get("超大单净流入", 0)),
                "large_net_inflow": float(latest.get("大单净流入", 0)),
                "medium_net_inflow": float(latest.get("中单净流入", 0)),
                "small_net_inflow": float(latest.get("小单净流入", 0)),
                "is_main_force_inflow": float(latest.get("主力净流入", 0)) > 0,
            }
            
            logger.info(f"股票 {symbol} 主力净流入：{result['main_force_net_inflow']:.2f} 万元")
            return result
            
        except Exception as e:
            logger.error(f"获取主力资金流失败：{e}")
            return {}
    
    def get_northbound_flow(self, symbol: str) -> pd.DataFrame:
        """
        获取北向资金（沪深股通）持股数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            北向资金持股 DataFrame
            
        数据字段示例:
            - 持股数量
            - 持股比例
            - 持股市值
            - 增持/减持数量
        """
        try:
            df = ak.stock_hsgt_hold_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 北向资金数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取股票 {symbol} 北向资金持股成功")
            return df
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 北向资金持股失败：{e}")
            return pd.DataFrame()
    
    def get_northbound_flow_daily(self) -> pd.DataFrame:
        """
        获取北向资金每日净流入数据
        
        Returns:
            北向资金日度净流入 DataFrame
        """
        try:
            # 尝试使用 stock_hsgt_hist_em 接口
            df = ak.stock_hsgt_hist_em()
            
            if df is None or df.empty:
                logger.warning("北向资金日度数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取北向资金日度数据成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取北向资金日度数据失败：{e}")
            return pd.DataFrame()
    
    def get_dragon_tiger_list(self, symbol: str) -> pd.DataFrame:
        """
        获取龙虎榜数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            龙虎榜 DataFrame
            
        数据字段示例:
            - 买入营业部
            - 买入金额
            - 卖出营业部
            - 卖出金额
            - 净买入额
        """
        try:
            # 尝试使用不带参数的接口获取个股龙虎榜
            df = ak.stock_lhb_detail_em()
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 龙虎榜数据为空")
                return pd.DataFrame()
            
            # 筛选指定股票的数据
            if '代码' in df.columns:
                df = df[df['代码'] == symbol]
            
            logger.info(f"获取股票 {symbol} 龙虎榜成功")
            return df
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 龙虎榜失败：{e}")
            return pd.DataFrame()
    
    def get_dragon_tiger_summary(self, date: str = None) -> pd.DataFrame:
        """
        获取龙虎榜汇总数据
        
        Args:
            date: 日期（YYYYMMDD 格式，默认为最新）
        
        Returns:
            龙虎榜汇总 DataFrame
        """
        try:
            if date:
                df = ak.stock_lhb_yybph_em()
            else:
                df = ak.stock_lhb_yybph_em()
            
            if df is None or df.empty:
                logger.warning("龙虎榜汇总数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取龙虎榜汇总数据成功")
            return df
            
        except Exception as e:
            logger.error(f"获取龙虎榜汇总数据失败：{e}")
            return pd.DataFrame()
    
    def get_institutional_holdings(self, symbol: str) -> pd.DataFrame:
        """
        获取机构持股数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            机构持股 DataFrame
            
        数据字段示例:
            - 机构名称
            - 持股数量
            - 持股比例
            - 增减变化
        """
        try:
            df = ak.stock_institute_hold_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 机构持股数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取股票 {symbol} 机构持股成功，共 {len(df)} 家机构")
            return df
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 机构持股失败：{e}")
            return pd.DataFrame()
    
    def get_main_force_rank(self, period: str = "10d") -> pd.DataFrame:
        """
        获取主力资金净流入排行榜
        
        Args:
            period: 统计周期
                - "3d": 3 日
                - "5d": 5 日
                - "10d": 10 日
                - "20d": 20 日
        
        Returns:
            主力资金排行榜 DataFrame
        """
        try:
            df = ak.stock_fund_flow_individual_rank(symbol_type="sh", period=period)
            
            if df is None or df.empty:
                logger.warning(f"主力资金排行榜（{period}）数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取主力资金排行榜（{period}）成功，共 {len(df)} 只股票")
            return df
            
        except Exception as e:
            logger.error(f"获取主力资金排行榜失败：{e}")
            return pd.DataFrame()
    
    def analyze_capital_flow(
        self,
        symbol: str
    ) -> Dict[str, Any]:
        """
        综合分析资金流向
        
        Args:
            symbol: 股票代码
        
        Returns:
            资金流分析字典
        """
        try:
            # 获取各类资金流数据
            main_force = self.get_main_force_flow(symbol)
            northbound = self.get_northbound_flow(symbol)
            institutional = self.get_institutional_holdings(symbol)
            
            analysis = {
                "symbol": symbol,
                "main_force": main_force,
                "northbound": {},
                "institutional": {},
                "overall_signal": "neutral"
            }
            
            # 分析北向资金
            if not northbound.empty:
                latest_nb = northbound.iloc[0]
                analysis["northbound"] = {
                    "holding_shares": float(latest_nb.get("持股数量", 0)),
                    "holding_ratio": float(latest_nb.get("持股比例", 0)),
                    "holding_value": float(latest_nb.get("持股市值", 0)),
                }
            
            # 分析机构持股
            if not institutional.empty:
                total_shares = institutional["持股数量"].sum()
                total_ratio = institutional["持股比例"].sum() if "持股比例" in institutional.columns else 0
                analysis["institutional"] = {
                    "institution_count": len(institutional),
                    "total_shares": total_shares,
                    "total_ratio": total_ratio,
                }
            
            # 综合判断信号
            signals = []
            
            if main_force.get("is_main_force_inflow", False):
                signals.append("main_force_inflow")
            
            if analysis["northbound"].get("holding_ratio", 0) > 0:
                signals.append("northbound_holding")
            
            if analysis["institutional"].get("institution_count", 0) > 5:
                signals.append("institutional_interest")
            
            # 根据信号数量判断
            if len(signals) >= 3:
                analysis["overall_signal"] = "strong_buy"
            elif len(signals) == 2:
                analysis["overall_signal"] = "buy"
            elif len(signals) == 1:
                analysis["overall_signal"] = "neutral"
            else:
                analysis["overall_signal"] = "weak"
            
            logger.info(f"股票 {symbol} 资金流分析完成，信号：{analysis['overall_signal']}")
            return analysis
            
        except Exception as e:
            logger.error(f"资金流综合分析失败：{e}")
            return {}
    
    def get_industry_fund_flow_rank(self) -> pd.DataFrame:
        """
        获取行业资金净流入排行
        
        Returns:
            行业资金流排行 DataFrame
        """
        try:
            df = ak.stock_fund_flow_industry()
            
            if df is None or df.empty:
                logger.warning("行业资金流排行数据为空")
                return pd.DataFrame()
            
            # 按主力净流入排序
            if "主力净流入" in df.columns:
                df = df.sort_values(by="主力净流入", ascending=False)
            
            logger.info(f"获取行业资金流排行成功，共 {len(df)} 个行业")
            return df
            
        except Exception as e:
            logger.error(f"获取行业资金流排行失败：{e}")
            return pd.DataFrame()
    
    def get_concept_fund_flow(self, concept_name: str) -> pd.DataFrame:
        """
        获取概念板块资金流向
        
        Args:
            concept_name: 概念名称
        
        Returns:
            概念资金流 DataFrame
        """
        try:
            df = ak.stock_fund_flow_concept(symbol=concept_name)
            
            if df is None or df.empty:
                logger.warning(f"概念 {concept_name} 资金流数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取概念 {concept_name} 资金流成功")
            return df
            
        except Exception as e:
            logger.error(f"获取概念 {concept_name} 资金流失败：{e}")
            return pd.DataFrame()
