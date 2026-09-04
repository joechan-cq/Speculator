"""
Industry Data Service
行业分析服务 - 提供行业板块数据获取与分析
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, Optional, List

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class IndustryDataService:
    """行业数据服务"""
    
    def __init__(self):
        """初始化行业数据服务"""
        pass
    
    def get_industry_list(self) -> List[Dict[str, Any]]:
        """
        获取行业板块列表
        
        Returns:
            行业列表，每个元素是一个字典
            
        数据字段示例:
            - 板块代码、板块名称
            - 最新价、涨跌幅、涨跌额
            - 成交量、成交额
        """
        try:
            # 使用 stock_sector_spot 获取板块行情列表
            df = ak.stock_sector_spot(indicator="新浪行业")
            
            if df is None or df.empty:
                logger.warning("行业板块列表数据为空")
                return []
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.debug(f"获取行业列表成功，共 {len(filtered_result)} 个行业")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取行业列表失败：{e}")
            return []
    
    def get_industry_quote(self, industry_name: str) -> List[Dict[str, Any]]:
        """
        获取行业实时行情（使用同花顺行业实时数据）
        
        Args:
            industry_name: 行业名称（如 "银行"、"新能源"）
        
        Returns:
            行业行情列表，包含最新数据
        
        数据字段示例:
            - 今开、昨收、最高、最低
            - 成交量、成交额
            - 板块涨幅、涨跌家数
            - 资金净流入
        """
        try:
            # 使用同花顺行业实时数据
            df = ak.stock_board_industry_info_ths(symbol=industry_name)
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} 行情数据为空")
                return []
            
            # 将键值对转换为字典格式
            data_dict = dict(zip(df['项目'].tolist(), df['值'].tolist()))
            
            # 添加行业名称
            data_dict['行业名称'] = industry_name
            
            # 转换为列表格式（保持与其他函数一致）
            result = [data_dict]
            
            logger.debug(f"获取行业 {industry_name} 实时行情成功")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 行情失败：{e}")
            return []

    def get_industry_fund_flow(self, rank_type: str = "即时") -> List[Dict[str, Any]]:
        """
        获取行业资金流向
        
        Args:
            rank_type: 排行类型
                - "即时": 即时资金流
                - "3 日排行": 3 日资金流排行
                - "5 日排行": 5 日资金流排行
                - "10 日排行": 10 日资金流排行
                - "20 日排行": 20 日资金流排行
        
        Returns:
            行业资金流列表，每个元素是一个字典
            
        数据字段示例:
            - 行业名称、行业指数
            - 主力净流入、超大单流入
            - 大单流入、中单流入、小单流入
            - 公司家数、领涨股
        """
        try:
            df = ak.stock_fund_flow_industry(symbol=rank_type)
            
            if df is None or df.empty:
                logger.warning(f"行业资金流数据为空")
                return []
            
            # 将日期列转换为字符串
            date_columns = [col for col in df.columns if '日期' in col or 'date' in col.lower()]
            for col in date_columns:
                df[col] = df[col].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.debug(f"获取行业资金流成功，共 {len(filtered_result)} 个行业")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取行业资金流失败：{e}")
            return []
    
    def get_industry_rank(self, rank_type: str = "rise") -> List[Dict[str, Any]]:
        """
        获取行业板块排行榜
        
        Args:
            rank_type: 排行榜类型
                - "rise": 涨幅榜
                - "fall": 跌幅榜
        
        Returns:
            行业排行榜列表，每个元素是一个字典
            
        数据字段示例:
            - 板块代码、板块名称
            - 最新价、涨跌幅、涨跌额
            - 成交量、成交额
        """
        try:
            # 获取行业资金流数据（包含涨跌幅）
            df = ak.stock_board_industry_name_em()
            if df is None or df.empty:
                logger.warning("行业板块数据为空")
                return []
            
            # 根据类型排序
            if rank_type == "rise":
                # 涨幅榜
                result = df.nlargest(50, '涨跌幅')
            elif rank_type == "fall":
                # 跌幅榜
                result = df.nsmallest(50, '涨跌幅')
            else:
                logger.warning(f"未知的排行榜类型：{rank_type}，使用涨幅榜")
                result = df.nlargest(50, '涨跌幅')
            
            # 将日期列转换为字符串
            date_columns = [col for col in result.columns if '日期' in col or 'date' in col.lower()]
            for col in date_columns:
                result[col] = result[col].astype(str)
            
            # 转换为字典列表
            result_list = result.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result_list:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.debug(f"获取行业{rank_type}榜成功，共 {len(filtered_result)} 个行业")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取行业板块排行榜失败：{e}")
            return []
    
    def get_industry_fund_flow_rank(self) -> List[Dict[str, Any]]:
        """
        获取行业资金流排行榜
        
        Returns:
            行业资金流排行榜列表，每个元素是一个字典
            
        数据字段:
            - 行业名称
            - 主力净流入
            - 公司家数
            - 领涨股
        """
        try:
            # 使用东方财富行业资金流向接口
            df = ak.stock_fund_flow_industry()
            
            if df is None or df.empty:
                logger.warning("行业资金流数据为空")
                return []
            
            # 标准化列名
            df = df.rename(columns={
                '行业': '行业名称',
                '净额': '主力净流入',
                '公司家数': '公司家数',
                '领涨股': '领涨股',
            })
            
            # 按主力净流入排序
            if '主力净流入' in df.columns:
                df = df.sort_values(by='主力净流入', ascending=False)
            
            # 将日期列转换为字符串
            date_columns = [col for col in df.columns if '日期' in col or 'date' in col.lower()]
            for col in date_columns:
                df[col] = df[col].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.debug(f"获取行业资金流排行榜成功，共 {len(filtered_result)} 个行业")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取行业资金流排行榜失败：{e}")
            return []
    
    def get_stock_industry(self, symbol: str) -> Optional[str]:
        """
        获取股票所属行业
        
        Args:
            symbol: 股票代码
        
        Returns:
            行业名称
        """
        try:
            # 优先使用巨潮资讯接口（stock_profile_cninfo）
            df = ak.stock_profile_cninfo(symbol=symbol)
            
            if df is not None and not df.empty and '所属行业' in df.columns:
                industry = str(df['所属行业'].iloc[0])
                if industry and industry != 'nan':
                    logger.debug(f"股票 {symbol} 所属行业（巨潮资讯）：{industry}")
                    return industry
            
            # 回退到东方财富接口（stock_individual_info_em）
            df = ak.stock_individual_info_em(symbol=symbol)
            
            if df is None or df.empty:
                return None
            
            industry_row = df[df['item'] == '行业']
            if not industry_row.empty:
                industry = str(industry_row['value'].values[0])  # type: ignore
                logger.debug(f"股票 {symbol} 所属行业（东方财富）：{industry}")
                return industry
            
            return None
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 所属行业失败：{e}")
            return None
    
    def get_industry_kline(
        self,
        industry_name: str,
        days: int = 100
    ) -> List[Dict[str, Any]]:
        """
        获取行业指数 K 线数据（日 K）
        
        Args:
            industry_name: 行业名称（如"通信线缆及配套"、"白酒Ⅱ"）
            days: 获取天数
        
        Returns:
            行业指数 K 线列表，每个元素是一个字典
            
        数据字段:
            - date: 日期
            - open: 开盘价
            - close: 收盘价
            - high: 最高价
            - low: 最低价
            - volume: 成交量
            - amount: 成交额
            - change: 涨跌幅
            - change_amount: 涨跌额
            - amplitude: 振幅
            - turnover_rate: 换手率
        """
        try:
            # 计算日期范围
            from datetime import datetime, timedelta
            end_date = datetime.now()
            start_date = end_date - timedelta(days)
            
            # 获取行业历史行情（默认日 K，不传 period 参数）
            df = ak.stock_board_industry_hist_em(
                symbol=industry_name,
                start_date=start_date.strftime("%Y%m%d"),
                end_date=end_date.strftime("%Y%m%d")
            )
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} K 线数据为空")
                return []
            
            # 统一列名
            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount",
                "涨跌幅": "change",
                "涨跌额": "change_amount",
                "振幅": "amplitude",
                "换手率": "turnover_rate"
            })
            
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"]).astype(str)
            
            # 转换为字典列表
            result = df.tail(days).to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.debug(f"获取行业 {industry_name} K 线成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} K 线失败：{e}")
            return []