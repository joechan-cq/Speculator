"""
Capital Flow Service
资金流向服务 - 提供主力资金等数据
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
        # 根据股票代码前缀判断市场
        market = "sh" if symbol.startswith("6") else "sz"
        # 带重试：akshare 东财接口易出现 RemoteDisconnected / ConnectionError 偶发失败
        last_err = None
        for attempt in range(3):
            try:
                df = ak.stock_individual_fund_flow(stock=symbol, market=market)
                if df is None or df.empty:
                    logger.warning(f"股票 {symbol} 资金流数据为空")
                    return []

                df = df.sort_values('日期', ascending=False).reset_index(drop=True)
                if '日期' in df.columns:
                    df['日期'] = df['日期'].astype(str)
                result = df.to_dict(orient='records')
                logger.debug(f"获取股票 {symbol} 资金流成功，共 {len(result)} 条记录（第 {attempt+1} 次尝试）")
                return result
            except Exception as e:
                last_err = e
                if attempt < 2:
                    import time
                    sleep_sec = 2 + attempt * 2  # 2s, 4s
                    logger.warning(f"股票 {symbol} 资金流第 {attempt+1} 次失败：{type(e).__name__}, {sleep_sec}s 后重试")
                    time.sleep(sleep_sec)
        logger.error(f"获取股票 {symbol} 资金流 3 次重试均失败：{last_err}")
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

    def get_dragon_tiger_list(self, date: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        [DEPRECATED] 请使用 LonghuDataService.get_daily_board。
        保留薄壳以兼容既有调用点。
        """
        from .longhu_data import LonghuDataService
        return LonghuDataService().get_daily_board(date=date)
    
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
