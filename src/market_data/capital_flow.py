"""
Capital Flow Service
资金流向服务 - 提供主力资金、北向资金、龙虎榜等数据
基于 AKShare 封装
"""

import akshare as ak
from typing import Dict, Any, List, Optional

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class CapitalFlowService:
    """资金流向服务"""
    
    def __init__(self):
        """初始化资金流向服务"""
        pass
    
    def get_stock_fund_flow(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取个股资金流向
        
        Args:
            symbol: 股票代码（如 "600519"）
        
        Returns:
            资金流列表，每个元素是一个字典
            
        数据字段示例:
            - 日期、收盘价、涨跌幅
            - 主力净流入 - 净额、主力净流入 - 净占比
            - 超大单净流入 - 净额、超大单净流入 - 净占比
            - 大单净流入 - 净额、大单净流入 - 净占比
            - 中单净流入 - 净额、中单净流入 - 净占比
            - 小单净流入 - 净额、小单净流入 - 净占比
        """
        try:
            # 根据股票代码前缀判断市场
            market = "sh" if symbol.startswith("6") else "sz"
            df = ak.stock_individual_fund_flow(stock=symbol, market=market)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 资金流数据为空")
                return []
            
            # 按日期降序排序，最新数据在第一行
            df = df.sort_values('日期', ascending=False).reset_index(drop=True)
            
            # 将日期列转换为字符串
            if '日期' in df.columns:
                df['日期'] = df['日期'].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            logger.debug(f"获取股票 {symbol} 资金流成功，共 {len(result)} 条记录")
            return result
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取股票 {symbol} 资金流失败：{error_msg}")
            
            # 提供更友好的错误提示
            if "接口" in error_msg or "访问" in error_msg:
                logger.warning(f"AKShare 接口暂时不可用，请稍后重试")
            elif "代码" in error_msg or "stock" in error_msg:
                logger.warning(f"股票代码 {symbol} 可能无效或市场代码错误（应为 sh/sz）")
            
            return []
    
    def get_main_force_flow(self, symbol: str) -> Dict[str, Any]:
        """
        获取主力资金流向摘要
        
        Args:
            symbol: 股票代码
        
        Returns:
            主力资金流字典
        """
        try:
            fund_flow_list = self.get_stock_fund_flow(symbol)
            
            if not fund_flow_list:
                return {}
            
            # 获取最新数据（已按日期降序排序，第 1 条是最新）
            latest = fund_flow_list[0]
            
            # 获取实际的字段名（避免字符编码问题）
            field_names: Dict[str, Optional[str]] = {
                'main_force': None,
                'super_large': None,
                'large': None,
                'medium': None,
                'small': None
            }
            
            for key in latest.keys():
                if '净额' in key and '占比' not in key:
                    if '主力' in key:
                        field_names['main_force'] = key
                    elif '超大单' in key:
                        field_names['super_large'] = key
                    elif '大单' in key:
                        field_names['large'] = key
                    elif '中单' in key:
                        field_names['medium'] = key
                    elif '小单' in key:
                        field_names['small'] = key
            
            result = {
                "main_force_net_inflow": float(latest[field_names['main_force']]) if field_names['main_force'] else 0.0,
                "super_large_net_inflow": float(latest[field_names['super_large']]) if field_names['super_large'] else 0.0,
                "large_net_inflow": float(latest[field_names['large']]) if field_names['large'] else 0.0,
                "medium_net_inflow": float(latest[field_names['medium']]) if field_names['medium'] else 0.0,
                "small_net_inflow": float(latest[field_names['small']]) if field_names['small'] else 0.0,
                "is_main_force_inflow": float(latest[field_names['main_force']]) > 0 if field_names['main_force'] else False,
            }
            
            # AKShare 返回的单位是元，转换为万元显示
            logger.debug(f"股票 {symbol} 主力净流入：{result['main_force_net_inflow']/10000:.2f} 万元")
            return result
            
        except Exception as e:
            logger.error(f"获取主力资金流失败：{e}")
            return {}

    def get_northbound_flow_daily(self) -> List[Dict[str, Any]]:
        """
        获取北向资金每日流入数据
        
        Returns:
            北向资金日度数据列表，每个元素是一个字典
            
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
                return []
            
            # 按日期降序排序，最新数据在第一行
            df = df.sort_values('日期', ascending=False).reset_index(drop=True)
            
            # 将日期列转换为字符串
            if '日期' in df.columns:
                df['日期'] = df['日期'].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            logger.debug(f"获取北向资金日度数据成功，共 {len(result)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取北向资金日度数据失败：{e}")
            return []
    
    def get_dragon_tiger_list(self, date: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取指定日期的龙虎榜数据
        
        Args:
            date: 日期（YYYYMMDD 格式，默认为今日）
        
        Returns:
            龙虎榜列表，每个元素是一个字典
            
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
                return []
            
            # 将日期列转换为字符串
            if '日期' in df.columns:
                df['日期'] = df['日期'].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            logger.debug(f"获取{date}龙虎榜数据成功，共 {len(result)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取龙虎榜数据失败：{e}")
            return []
    
    def get_industry_fund_flow_rank(self, symbol: str = "即时") -> List[Dict[str, Any]]:
        """
        获取行业资金净流入排行
        
        Args:
            symbol: 时间周期（"即时"、"3 日"、"5 日"、"10 日"、"20 日"，默认为"即时"）
        
        Returns:
            行业资金流排行列表，每个元素是一个字典
            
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
                return []
            
            # 按净额排序（净额=净流入）
            if "净额" in df.columns:
                df = df.sort_values(by="净额", ascending=False)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            logger.debug(f"获取行业资金流排行成功（{symbol}），共 {len(result)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业资金流排行失败：{e}")
            return []
    
    def get_concept_fund_flow(self, symbol: str = "即时") -> List[Dict[str, Any]]:
        """
        获取概念板块资金流向排行
        
        Args:
            symbol: 时间周期（"即时"、"3 日"、"5 日"、"10 日"、"20 日"，默认为"即时"）
        
        Returns:
            概念资金流排行列表，每个元素是一个字典
            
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
                return []
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            logger.debug(f"获取概念板块资金流排行成功（{symbol}），共 {len(result)} 个概念")
            return result
            
        except Exception as e:
            logger.error(f"获取概念板块资金流失败：{e}")
            return []
