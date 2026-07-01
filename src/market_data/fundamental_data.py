"""
Fundamental Data Service
基本面数据服务 - 提供上市公司基本面数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
import requests
import time
from typing import Dict, Any, List, Optional

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()

# 全量行情数据短时缓存，避免 batch 时重复拉取
_quote_cache: Dict[str, Any] = {
    "em":   {"df": None, "ts": 0.0},
    "sina": {"df": None, "ts": 0.0},
}
_QUOTE_CACHE_TTL = 300.0     # 缓存 5 分钟
_SOURCE_COOLDOWN  = 120.0    # 某源失败后，120 秒内跳过


def get_circulating_market_cap(symbol: str) -> Optional[float]:
    """
    获取单只股票的流通市值（元）。
    直接调用东方财富行情 API，比 stock_individual_info_em 更稳定。
    """
    # 判断市场前缀：6xx/5xx → 沪市(1)，其他 → 深市(0)
    market = "1" if symbol.startswith(("6", "5")) else "0"
    try:
        resp = requests.get(
            "https://push2.eastmoney.com/api/qt/stock/get",
            params={
                "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                "fltt": "2",
                "invt": "2",
                "fields": "f117",   # f117 = 流通市值
                "secid": f"{market}.{symbol}",
            },
            timeout=5,
        )
        data = resp.json().get("data") or {}
        val = data.get("f117")
        return float(val) if val else None
    except Exception as e:
        logger.debug(f"获取流通市值失败 {symbol}：{e}")
        return None


def _get_em_df() -> Optional[pd.DataFrame]:
    """拉取/复用东方财富全量行情 DataFrame"""
    cache = _quote_cache["em"]
    now = time.time()
    if cache["df"] is not None and now - cache["ts"] < _QUOTE_CACHE_TTL:
        return cache["df"]                          # 缓存命中，直接返回
    if now - cache["ts"] < _SOURCE_COOLDOWN and cache["df"] is None:
        return None                                 # 在冷却期且上次失败，跳过
    try:
        df = ak.stock_zh_a_spot_em()
        cache["df"] = df
        cache["ts"] = now
        return df
    except Exception as e:
        cache["df"] = None
        cache["ts"] = now                           # 记录失败时间，触发冷却
        logger.warning(f"东方财富全量行情获取失败，进入冷却期：{e}")
        return None


def _get_sina_df() -> Optional[pd.DataFrame]:
    """拉取/复用新浪全量行情 DataFrame"""
    cache = _quote_cache["sina"]
    now = time.time()
    if cache["df"] is not None and now - cache["ts"] < _QUOTE_CACHE_TTL:
        return cache["df"]
    try:
        df = ak.stock_zh_a_spot()
        cache["df"] = df
        cache["ts"] = now
        return df
    except Exception as e:
        cache["df"] = None
        cache["ts"] = now
        logger.error(f"新浪全量行情获取失败：{e}")
        return None


class FundamentalDataService:
    """基本面数据服务"""

    def __init__(self):
        pass

    def get_stock_quote(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票实时行情（多数据源容错 + 全量数据缓存）

        数据源优先级:
        1. 东方财富（数据全，速度快）；失败后进入 120s 冷却，批量时不重试
        2. 新浪财经（备用数据源）
        """
        # 尝试东方财富
        df = _get_em_df()
        if df is not None and not df.empty:
            result = df[df['代码'] == symbol]
            if not result.empty:
                return result.to_dict(orient='records')  # type: ignore
            logger.warning(f"东方财富数据中未找到股票 {symbol}，切换到新浪")

        # 尝试新浪财经
        df = _get_sina_df()
        if df is None or df.empty:
            return []

        symbol_with_market = f"sh{symbol}" if symbol.startswith(('6', '9')) else f"sz{symbol}"
        result = df[df['代码'] == symbol_with_market]
        return result.to_dict(orient='records')  # type: ignore
    
    def get_stock_info(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票基本信息（多数据源容错）
        
        Args:
            symbol: 股票代码
        
        Returns:
            基本信息列表，每个元素是一个字典
        
        数据源优先级:
        1. 东方财富（数据全）
        2. 巨潮资讯（备用数据源）
        """
        # 尝试东方财富
        try:
            df = ak.stock_individual_info_em(symbol=symbol)
            if not df.empty:
                # 转换为字典列表
                return df.to_dict(orient='records')
        except Exception as e:
            logger.warning(f"东方财富获取失败，切换到巨潮资讯：{e}")
        
        # 尝试巨潮资讯
        try:
            df = ak.stock_profile_cninfo(symbol=symbol)
            return df.to_dict(orient='records')  # type: ignore
        except Exception as e:
            logger.error(f"巨潮资讯获取失败：{e}")
            return []
    
    def get_main_stock_holder(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票主要股东信息
        
        Args:
            symbol: 股票代码（如 "600519"）
        
        Returns:
            主要股东列表，每个元素是一个字典
            
        数据字段示例:
            - 编号
            - 股东名称
            - 持股数量
            - 持股比例
            - 股本性质
            - 截至日期
            - 公告日期
            - 股东说明
            - 股东总数
            - 平均持股数
        """
        try:
            df = ak.stock_main_stock_holder(stock=symbol)
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 主要股东数据为空")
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
            
            logger.debug(f"获取股票 {symbol} 主要股东信息成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 主要股东信息失败：{e}")
            return []
