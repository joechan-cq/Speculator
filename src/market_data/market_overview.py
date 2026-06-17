"""
Market Overview Service
市场概览服务 - 提供市场情绪、涨跌统计等数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, Optional, List
from datetime import datetime

# 大宗商品商品代码映射字典（郑州商品交易所、大连商品交易所、上海期货交易所）
COMMODITY_NAME_MAP = {
    # 大连商品交易所
    'A': '豆一',
    'B': '豆二',
    'C': '玉米',
    'CS': '玉米淀粉',
    'EB': '苯乙烯',
    'EG': '乙二醇',
    'I': '铁矿石',
    'J': '焦炭',
    'JD': '鸡蛋',
    'JM': '焦煤',
    'L': '塑料',
    'LH': '生猪',
    'M': '豆粕',
    'P': '棕榈油',
    'PP': '聚丙烯',
    'V': 'PVC',
    'Y': '豆油',
    
    # 郑州商品交易所
    'CF': '棉花',
    'CY': '棉纱',
    'FG': '玻璃',
    'MA': '甲醇',
    'OI': '菜籽油',
    'PF': '短纤',
    'PM': '普麦',
    'PX': '对二甲苯',
    'RM': '菜籽粕',
    'SA': '纯碱',
    'SF': '硅铁',
    'SH': '烧碱',
    'SM': '锰硅',
    'SR': '白糖',
    'TA': 'PTA',
    'UR': '尿素',
    'WH': '强麦',
    
    # 上海期货交易所
    'AG': '白银',
    'AL': '沪铝',
    'AU': '黄金',
    'BR': '溴苯',
    'BU': '沥青',
    'CU': '沪铜',
    'FU': '燃油',
    'HC': '热卷',
    'NI': '沪镍',
    'PB': '沪铅',
    'RB': '螺纹钢',
    'RU': '橡胶',
    'SN': '沪锡',
    'SP': '纸浆',
    'SS': '不锈钢',
    'WR': '线材',
    'ZN': '沪锌',
    
    # 广州期货交易所
    'LC': '碳酸锂',
    'SI': '工业硅',
}

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class MarketOverviewService:
    """市场概览服务"""
    
    def __init__(self):
        """初始化市场概览服务"""
        pass
    
    def get_market_sentiment(self) -> Dict[str, Any]:
        """
        获取市场情绪指标
        
        Returns:
            市场情绪字典
            
        数据字段:
            - rise_count: 上涨家数
            - fall_count: 下跌家数
            - limit_up: 涨停家数
            - limit_down: 跌停家数
            - sentiment: 市场情绪评价（偏暖/中性/偏冷）
            - date: 统计日期
        """
        try:
            result = {}
            
            # 获取涨跌家数
            try:
                sentiment_df = ak.stock_market_activity_legu()
                if not sentiment_df.empty:
                    for _, row in sentiment_df.iterrows():
                        item_name = str(row.get('item', ''))
                        item_value = row.get('value', 0)
                        
                        if '上涨' in item_name and '涨停' not in item_name:
                            result['rise_count'] = int(item_value) if item_value else 0
                        elif '下跌' in item_name and '跌停' not in item_name:
                            result['fall_count'] = int(item_value) if item_value else 0
                        elif '涨停' in item_name and '真实' not in item_name and 'st' not in item_name.lower():
                            result['limit_up'] = int(item_value) if item_value else 0
                        elif '跌停' in item_name and '真实' not in item_name and 'st' not in item_name.lower():
                            result['limit_down'] = int(item_value) if item_value else 0
                        elif item_name == '统计日期':
                            result['date'] = str(item_value)
            except Exception as e:
                logger.warning(f"获取涨跌家数失败：{e}")
            
            # 计算市场情绪评价
            rise_count = result.get('rise_count', 0)
            fall_count = result.get('fall_count', 0)
            total = rise_count + fall_count
            
            if total > 0:
                rise_ratio = rise_count / total
                if rise_ratio > 0.7:
                    result['sentiment'] = '偏暖'
                elif rise_ratio > 0.4:
                    result['sentiment'] = '中性'
                else:
                    result['sentiment'] = '偏冷'
            else:
                result['sentiment'] = '未知'
            
            logger.debug(f"获取市场情绪成功：{result.get('sentiment', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取市场情绪失败：{e}")
            return {}
    
    def get_global_indices(self) -> List[Dict[str, Any]]:
        """
        获取全球主要股指行情
        
        Returns:
            全球股指列表，每个元素是一个字典
            
        数据字段:
            - 代码：指数代码
            - 名称：指数名称
            - 最新价：当前价格
            - 涨跌额：涨跌金额
            - 涨跌幅：涨跌百分比
            - 开盘价、最高价、最低价、昨收价
            - 振幅：日内振幅
            - 最新行情时间：数据更新时间
        """
        try:
            # 获取全球股指数据
            df = ak.index_global_spot_em()
            
            if df is None or df.empty:
                logger.warning("获取全球股指数据为空")
                return []
            
            # 将日期列转换为字符串
            date_columns = [col for col in df.columns if '日期' in col or 'date' in col.lower() or '时间' in col]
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
            
            logger.debug(f"获取全球股指成功，共 {len(filtered_result)} 个指数")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取全球股指失败：{e}")
            return []
    
    def get_commodity_prices(self) -> List[Dict[str, Any]]:
        """
        获取大宗商品现货价格
        
        Returns:
            大宗商品价格列表，每个元素是一个字典
            
        数据字段:
            - date: 日期
            - symbol: 商品代码
            - symbol_name: 商品名称（中文）
            - spot_price: 现货价格
            - near_contract: 近月合约
            - near_contract_price: 近月合约价格
            - dominant_contract: 主力合约
            - dominant_contract_price: 主力合约价格
            - near_basis: 近月基差
            - dom_basis: 主力基差
        """
        try:
            # 获取大宗商品现货价格
            df = ak.futures_spot_price()
            
            if df is None or df.empty:
                logger.warning("大宗商品价格数据为空")
                return []
            
            # 添加商品名称列
            df['symbol_name'] = df['symbol'].map(lambda x: COMMODITY_NAME_MAP.get(x, x))
            
            # 将日期列转换为字符串
            if 'date' in df.columns:
                df['date'] = df['date'].astype(str)
            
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
            
            logger.debug(f"获取大宗商品价格成功，共 {len(filtered_result)} 个商品")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取大宗商品价格失败：{e}")
            return []
    
    def get_exchange_rate(self) -> Dict[str, Any]:
        """
        获取人民币汇率（最近 7 天）
        
        Returns:
            汇率字典
            
        数据字段:
            - usd_cny: 美元/人民币最新中间价
            - data: 最近 7 天的汇率数据列表
        """
        try:
            from datetime import datetime, timedelta
            
            # 计算最近 7 天的日期
            end_date = datetime.now()
            start_date = end_date - timedelta(days=7)
            
            start_str = start_date.strftime('%Y%m%d')
            end_str = end_date.strftime('%Y%m%d')
            
            # 获取最近 7 天的汇率数据
            df = ak.currency_boc_sina(symbol='美元', start_date=start_str, end_date=end_str)
            
            if df is None or df.empty:
                logger.warning("汇率数据为空")
                return {"usd_cny": 0, "data": []}
            
            # 转换为字典列表
            df['日期'] = df['日期'].astype(str)
            data_list = df.to_dict(orient='records')
            
            # 过滤 NaN 值
            import math
            filtered_data = []
            for record in data_list:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_data.append(filtered_record)
            
            # 获取最新汇率（最后一行的央行中间价）
            latest_rate = 0
            for idx in range(len(df) - 1, -1, -1):
                middle_rate = df.iloc[idx].get('央行中间价')
                if middle_rate is not None and not (isinstance(middle_rate, float) and math.isnan(middle_rate)):
                    latest_rate = float(middle_rate)
                    break
            
            # 如果没有央行中间价，使用汇买价
            if latest_rate == 0:
                latest_rate = float(df.iloc[-1].get('中行汇买价', 0))
            
            result = {
                "usd_cny": latest_rate,
                "data": filtered_data
            }
            
            logger.debug(f"获取汇率成功：{latest_rate}")
            return result
            
        except Exception as e:
            logger.error(f"获取汇率失败：{e}")
            return {"usd_cny": 0, "data": []}
    
    def get_market_overview(self) -> Dict[str, Any]:
        """
        获取完整市场概览
        
        Returns:
            市场概览字典
        """
        try:
            result = {}
            
            # 市场情绪
            sentiment = self.get_market_sentiment()
            result['market_sentiment'] = sentiment
            
            # 汇率
            exchange_rate = self.get_exchange_rate()
            result['exchange_rate'] = exchange_rate
            
            # 全球市场
            global_indices = self.get_global_indices()
            if global_indices:
                result['global_indices'] = global_indices
            
            # 大宗商品
            commodities = self.get_commodity_prices()
            result['commodities'] = commodities
            
            logger.debug("获取完整市场概览成功")
            return result
            
        except Exception as e:
            logger.error(f"获取市场概览失败：{e}")
            return {}


_market_overview_service = None


def get_market_overview_service() -> MarketOverviewService:
    """获取市场概览服务单例"""
    global _market_overview_service
    if _market_overview_service is None:
        _market_overview_service = MarketOverviewService()
    return _market_overview_service
