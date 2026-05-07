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
            symbol: 股票代码（如 "600519"）
        
        Returns:
            资金流 DataFrame（按日期降序排序，最新数据在第一行）
            
        数据字段示例:
            - 主力净流入 - 净额
            - 超大单净流入 - 净额
            - 大单净流入 - 净额
            - 中单净流入 - 净额
            - 小单净流入 - 净额
        """
        try:
            # 根据股票代码前缀判断市场
            market = "sh" if symbol.startswith("6") else "sz"
            df = ak.stock_individual_fund_flow(stock=symbol, market=market)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 资金流数据为空")
                return pd.DataFrame()
            
            # 按日期降序排序，最新数据在第一行
            df = df.sort_values('日期', ascending=False).reset_index(drop=True)
            
            logger.info(f"获取股票 {symbol} 资金流成功")
            return df
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取股票 {symbol} 资金流失败：{error_msg}")
            
            # 提供更友好的错误提示
            if "接口" in error_msg or "访问" in error_msg:
                logger.warning(f"AKShare 接口暂时不可用，请稍后重试")
            elif "代码" in error_msg or "stock" in error_msg:
                logger.warning(f"股票代码 {symbol} 可能无效或市场代码错误（应为 sh/sz）")
            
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
            
            # 获取最新数据（已按日期降序排序，iloc[0] 是最新）
            latest = df.iloc[0]
            
            # 获取实际的字段名（避免字符编码问题）
            field_names = {
                'main_force': None,
                'super_large': None,
                'large': None,
                'medium': None,
                'small': None
            }
            
            for col in df.columns:
                if '净额' in col and '占比' not in col:
                    if '主力' in col:
                        field_names['main_force'] = col
                    elif '超大单' in col:
                        field_names['super_large'] = col
                    elif '大单' in col:
                        field_names['large'] = col
                    elif '中单' in col:
                        field_names['medium'] = col
                    elif '小单' in col:
                        field_names['small'] = col
            
            result = {
                "main_force_net_inflow": float(latest[field_names['main_force']]),
                "super_large_net_inflow": float(latest[field_names['super_large']]),
                "large_net_inflow": float(latest[field_names['large']]),
                "medium_net_inflow": float(latest[field_names['medium']]),
                "small_net_inflow": float(latest[field_names['small']]),
                "is_main_force_inflow": float(latest[field_names['main_force']]) > 0,
            }
            
            # AKShare 返回的单位是元，转换为万元显示
            logger.info(f"股票 {symbol} 主力净流入：{result['main_force_net_inflow']/10000:.2f} 万元")
            return result
            
        except Exception as e:
            logger.error(f"获取主力资金流失败：{e}")
            return {}

    def get_northbound_flow_daily(self) -> pd.DataFrame:
        """
        获取北向资金每日流入数据
        
        Returns:
            北向资金日度数据 DataFrame（按日期降序排序，最新数据在第一行）
            
        数据字段示例:
            - 日期
            - 当日资金流入（净流入额）
            - 当日成交净买额（净买入额）
            - 买入成交额
            - 卖出成交额
            - 历史累计净买额
            - 当日余额
            - 持股市值
            - 领涨股及涨跌幅
            - 沪深 300 及涨跌幅
        """
        try:
            df = ak.stock_hsgt_hist_em(symbol='北向资金')
            
            if df is None or df.empty:
                logger.warning("北向资金日度数据为空")
                return pd.DataFrame()
            
            # 按日期降序排序，最新数据在第一行
            df = df.sort_values('日期', ascending=False).reset_index(drop=True)
            
            logger.info(f"获取北向资金日度数据成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取北向资金日度数据失败：{e}")
            return pd.DataFrame()
    
    def get_dragon_tiger_list(self, date: str = None) -> pd.DataFrame:
        """
        获取指定日期的龙虎榜数据
        
        Args:
            date: 日期（YYYYMMDD 格式，默认为今日）
        
        Returns:
            龙虎榜 DataFrame
            
        数据字段示例:
            - 代码、名称
            - 收盘价、涨跌幅
            - 龙虎榜原因
            - 龙虎榜净买额、买入额、卖出额
            - 市场总成交额
            - 上榜后 1 日/2 日/5 日/10 日涨跌幅
        """
        import datetime
        
        try:
            # 如果没有指定日期，使用今日日期
            if date is None:
                date = datetime.datetime.now().strftime("%Y%m%d")
            
            # 使用东方财富数据源
            df = ak.stock_lhb_detail_em(start_date=date, end_date=date)
            
            if df is None or df.empty:
                logger.warning(f"{date}龙虎榜数据为空（可能当日无股票上榜）")
                return pd.DataFrame()
            
            logger.info(f"获取{date}龙虎榜数据成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取龙虎榜数据失败：{e}")
            return pd.DataFrame()
    
    def get_industry_fund_flow_rank(self, symbol: str = "即时") -> pd.DataFrame:
        """
        获取行业资金净流入排行
        
        Args:
            symbol: 时间周期（"即时"、"3 日"、"5 日"、"10 日"、"20 日"，默认为"即时"）
        
        Returns:
            行业资金流排行 DataFrame
            
        数据字段示例:
            - 序号、行业
            - 行业指数、行业 - 涨跌幅
            - 流入资金、流出资金、净额
            - 公司家数
            - 领涨股及涨跌幅
        """
        try:
            df = ak.stock_fund_flow_industry(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning("行业资金流排行数据为空")
                return pd.DataFrame()
            
            # 按净额排序（净额=净流入）
            if "净额" in df.columns:
                df = df.sort_values(by="净额", ascending=False)
            
            logger.info(f"获取行业资金流排行成功（{symbol}），共 {len(df)} 个行业")
            return df
            
        except Exception as e:
            logger.error(f"获取行业资金流排行失败：{e}")
            return pd.DataFrame()
    
    def get_concept_fund_flow(self, symbol: str = "即时") -> pd.DataFrame:
        """
        获取概念板块资金流向排行
        
        Args:
            symbol: 时间周期（"即时"、"3 日"、"5 日"、"10 日"、"20 日"，默认为"即时"）
        
        Returns:
            概念资金流排行 DataFrame
            
        数据字段示例:
            - 序号、行业（概念名称）
            - 行业指数、行业 - 涨跌幅
            - 流入资金、流出资金、净额
            - 公司家数
            - 领涨股及涨跌幅
        """
        try:
            df = ak.stock_fund_flow_concept(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning("概念板块资金流数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取概念板块资金流排行成功（{symbol}），共 {len(df)} 个概念")
            return df
            
        except Exception as e:
            logger.error(f"获取概念板块资金流失败：{e}")
            return pd.DataFrame()
