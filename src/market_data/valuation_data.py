"""
Valuation Data Service
估值分析服务 - 提供股票估值指标与 DCF 计算
基于 AKShare 封装 + 本地 valuation 缓存
"""

import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()

# ---------------- 本地 valuation 缓存（由 valuation_updater 维护，akshare stock_value_em 源） ----------------
_LOCAL_VAL_DIR = Path(__file__).resolve().parents[2] / "data" / "market_data" / "valuation"
_LOCAL_VAL_CACHE_TTL_SEC = 3600  # 单文件缓存 TTL
_val_df_cache: Dict[str, "tuple[float, pd.DataFrame]"] = {}  # symbol -> (loaded_at, df)


def _load_local_valuation(symbol: str) -> Optional[pd.DataFrame]:
    """
    按股票分片读取本地估值数据（{symbol}.parquet），带每股独立内存缓存（TTL 1h）。

    返回 DataFrame（含 trade_date, close, pe_ttm, pe, pb, total_mv, circ_mv, ... 等列）
    或 None（文件不存在/读取失败/为空）。

    和 kline 一样按股分片 — 单文件读取 < 50ms，无需提前 concat 全市场。
    """
    now = datetime.now().timestamp()
    cached = _val_df_cache.get(symbol)
    if cached is not None and (now - cached[0]) < _LOCAL_VAL_CACHE_TTL_SEC:
        return cached[1]

    p = _LOCAL_VAL_DIR / f"{symbol}.parquet"
    if not p.exists():
        return None
    try:
        df = pd.read_parquet(p)
        if df.empty or "trade_date" not in df.columns:
            return None
        df["trade_date"] = df["trade_date"].astype(str)
        df = df.sort_values("trade_date").reset_index(drop=True)
        _val_df_cache[symbol] = (now, df)
        return df
    except Exception:
        return None


class ValuationDataService:
    """估值数据服务"""

    def __init__(self):
        """初始化估值数据服务"""
        pass

    def _pe_percentile_from_local(self, symbol: str, months: int) -> Optional[Dict[str, Any]]:
        """
        从本地 valuation 缓存计算 PE 分位。缺数据/样本不足返回 None 以 fallback。

        数据源：ak.stock_value_em(symbol) 落盘，字段 `pe_ttm`。
        Returns: percentile 字典 or None
        """
        df = _load_local_valuation(symbol)
        if df is None or "pe_ttm" not in df.columns:
            return None
        if len(df) < 60:  # 少于 ~3 个月样本
            return None
        # months 月 = months*21 交易日
        window = df.tail(months * 21).copy()
        pe_series = pd.to_numeric(window["pe_ttm"], errors="coerce").dropna()
        pe_series = pe_series[pe_series > 0]  # 过滤亏损股/异常值
        if len(pe_series) < 30:
            return None
        current_pe = float(pe_series.iloc[-1])
        if current_pe <= 0:
            return {
                "current_pe": current_pe,
                "percentile": None,
                "pe_invalid": True,
                "reason": "PE ≤ 0（公司亏损或数据异常），请改用 PB 或 PS 指标",
            }
        hist = pe_series.tolist()
        percentile = sum(1 for pe in hist if pe < current_pe) / len(hist) * 100
        return {
            "current_pe": round(current_pe, 3),
            "percentile": round(percentile, 2),
            "pe_min": float(min(hist)),
            "pe_max": float(max(hist)),
            "pe_median": float(sorted(hist)[len(hist) // 2]),
            "pe_mean": float(sum(hist) / len(hist)),
            "_source": "local",
        }

    def _pb_percentile_from_local(self, symbol: str, months: int) -> Optional[Dict[str, Any]]:
        """从本地 valuation 缓存计算 PB 分位。"""
        df = _load_local_valuation(symbol)
        if df is None or "pb" not in df.columns:
            return None
        if len(df) < 60:
            return None
        window = df.tail(months * 21).copy()
        pb_series = pd.to_numeric(window["pb"], errors="coerce").dropna()
        pb_series = pb_series[pb_series > 0]
        if len(pb_series) < 30:
            return None
        current_pb = float(pb_series.iloc[-1])
        hist = pb_series.tolist()
        percentile = sum(1 for pb in hist if pb < current_pb) / len(hist) * 100
        return {
            "current_pb": round(current_pb, 3),
            "percentile": round(percentile, 2),
            "_source": "local",
        }

    def calculate_pb_percentile(self, symbol: str, months: int = 36) -> Dict[str, Any]:
        """计算当前 PB 在历史中的分位点（本地优先，失败返回空）。"""
        local = self._pb_percentile_from_local(symbol, months)
        if local is not None:
            return local
        # fallback: 现场拉取
        try:
            data = self.get_stock_pe_pb(symbol)
            if not data:
                return {}
            hist = [float(r.get("市净率", 0) or 0) for r in data if r.get("市净率")]
            hist = [v for v in hist if v > 0]
            if not hist:
                return {}
            current_pb = hist[0]
            # 取 months 个月窗口
            hist_window = hist[:months * 21] if len(hist) > months * 21 else hist
            percentile = sum(1 for pb in hist_window if pb < current_pb) / len(hist_window) * 100
            return {"current_pb": round(current_pb, 3), "percentile": round(percentile, 2)}
        except Exception as e:
            logger.error(f"计算 PB 分位点失败：{e}")
            return {}

    # 注：股息率不本地化（stock_value_em 不含 dv_ratio 字段）；get_dividend_yield 直接走原 akshare 路径。
    
    def get_stock_pe_pb(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票 PE/PB 数据（使用东方财富数据源）
        
        Args:
            symbol: 股票代码（如 "600000"）
        
        Returns:
            PE/PB 数据 DataFrame
            
        数据字段示例:
            - 数据日期
            - 当日收盘价
            - 当日涨跌幅
            - PE(TTM): 滚动市盈率
            - PE(静): 静态市盈率
            - 市净率: PB
            - PEG 值
            - 市现率
            - 市销率
        """
        try:
            # 使用东方财富估值数据 API
            df = ak.stock_value_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 估值数据为空")
                return []
            
            # 重命名列以匹配原有字段
            df = df.rename(columns={
                'PE(TTM)': '市盈率 TTM',
                'PE(静)': '市盈率',
                '市净率': '市净率',
                'PEG 值': 'PEG',
                '市销率': '市销率',
                '市现率': '市现率'
            })
            # 将日期列转换为字符串
            if '数据日期' in df.columns:
                df['数据日期'] = df['数据日期'].astype(str)
            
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
            
            logger.debug(f"获取股票 {symbol} PE/PB 成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} PE/PB 失败：{e}")
            return []
    
    def get_stock_valuation(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票综合估值指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            估值指标字典
        """
        try:
            # 获取 PE/PB 数据
            pe_pb_list = self.get_stock_pe_pb(symbol)
            if not pe_pb_list:
                return {}
            
            # 获取最新一期的估值数据
            latest = pe_pb_list[-1]
            
            valuation = {
                "pe": float(latest.get("市盈率", 0)),
                "pe_ttm": float(latest.get("市盈率 TTM", 0)),
                "pb": float(latest.get("市净率", 0)),
                "ps": float(latest.get("市销率", 0)) if latest.get("市销率") is not None else 0,
                "peg": float(latest.get("PEG", 0)) if latest.get("PEG") is not None else 0,
                "pcf": float(latest.get("市现率", 0)) if latest.get("市现率") is not None else 0,
            }
            
            logger.debug(f"获取股票 {symbol} 估值指标成功")
            return valuation
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值指标失败：{e}")
            return {}
    
    def get_pe_history(
        self,
        symbol: str,
        months: int = 3
    ) -> List[Dict[str, Any]]:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            months: 月数
        
        Returns:
            历史 PE 数据列表
        """
        try:
            # 获取完整的 PE/PB 历史数据
            data_list = self.get_stock_pe_pb(symbol)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 估值数据为空")
                return []
            
            # 提取市盈率相关列
            pe_columns = ['数据日期', '市盈率 TTM', '市盈率']
            
            # 检查是否有 PE 数据
            if len(data_list) > 0:
                has_pe = any(col in data_list[0] for col in pe_columns[1:])
                if not has_pe:
                    logger.warning(f"股票 {symbol} 没有市盈率历史数据")
                    return []
            
            # 按日期排序（倒序）
            from datetime import datetime, timedelta
            cutoff_date = datetime.now() - timedelta(days=months*30)
            
            filtered_data = []
            for record in data_list:
                if '数据日期' in record:
                    try:
                        record_date = pd.to_datetime(record['数据日期'])
                        if record_date >= cutoff_date:
                            # 只保留 PE 相关列
                            filtered_record = {
                                col: record[col] for col in pe_columns 
                                if col in record and record[col] is not None
                            }
                            if filtered_record:
                                filtered_data.append(filtered_record)
                    except Exception:
                        continue
            
            # 按日期倒序排序
            filtered_data.sort(key=lambda x: x.get('数据日期', ''), reverse=True)
            
            logger.debug(f"获取股票 {symbol} 历史 PE 成功，共 {len(filtered_data)} 条记录（{months}个月）")
            return filtered_data
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return []
    
    def calculate_pe_percentile(
        self,
        symbol: str,
        months: int = 36
    ) -> Dict[str, Any]:
        """
        计算当前 PE 在历史中的分位点

        先尝试本地 valuation 缓存（毫秒级），缺失或样本不足再 fallback akshare。
        """
        # 本地优先
        local = self._pe_percentile_from_local(symbol, months)
        if local is not None:
            return local

        # 原 akshare 路径
        try:
            pe_history = self.get_pe_history(symbol, months)
            
            if not pe_history:
                return {}
            
            current_pe = float(pe_history[0].get("市盈率", 0) or 0)

            if current_pe <= 0:
                # 亏损股 PE 无意义，返回说明而非空字典
                return {
                    "current_pe": current_pe,
                    "percentile": None,
                    "pe_invalid": True,
                    "reason": "PE ≤ 0（公司亏损或数据异常），请改用 PB 或 PS 指标",
                }
            
            # 计算分位点
            historical_pe = [record.get("市盈率", 0) for record in pe_history if record.get("市盈率") is not None]
            
            if not historical_pe:
                return {}
            
            # 计算当前 PE 在历史中的百分位
            percentile = sum(1 for pe in historical_pe if pe < current_pe) / len(historical_pe) * 100
            
            result = {
                "current_pe": current_pe,
                "percentile": percentile,
                "pe_min": float(min(historical_pe)),
                "pe_max": float(max(historical_pe)),
                "pe_median": float(sorted(historical_pe)[len(historical_pe)//2]),
                "pe_mean": float(sum(historical_pe) / len(historical_pe)),
            }
            
            logger.debug(f"股票 {symbol} 当前 PE 分位点：{percentile:.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算 PE 分位点失败：{e}")
            return {}

    def get_pe_valuation_range(
        self,
        symbol: str,
        months: int = 36
    ) -> Dict[str, Any]:
        """
        获取pe估值区间（基于历史分位点）
        
        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            估值区间字典
        """
        try:
            pe_percentile = self.calculate_pe_percentile(symbol, months)
            
            if not pe_percentile:
                return {}
            
            # 根据分位点判断估值水平
            percentile = pe_percentile["percentile"]

            # PE <= 0（亏损股），直接返回无效标记，不做分位比较
            if percentile is None:
                return {
                    "current_pe": pe_percentile.get("current_pe"),
                    "pe_invalid": True,
                    "reason": pe_percentile.get("reason", "PE 数据无效，请改用 PB 或 PS 指标"),
                }

            if percentile < 20:
                level = "极度低估"
                suggestion = "买入"
            elif percentile < 40:
                level = "低估"
                suggestion = "增持"
            elif percentile < 60:
                level = "合理"
                suggestion = "持有"
            elif percentile < 80:
                level = "高估"
                suggestion = "减持"
            else:
                level = "极度高估"
                suggestion = "卖出"
            
            result = {
                "current_pe": pe_percentile["current_pe"],
                "percentile": percentile,
                "valuation_level": level,
                "suggestion": suggestion,
                "pe_range": {
                    "min": pe_percentile["pe_min"],
                    "max": pe_percentile["pe_max"],
                    "median": pe_percentile["pe_median"]
                }
            }
            
            logger.debug(f"股票 {symbol} pe估值水平：{level}（{percentile:.1f}%分位）")
            return result

        except Exception as e:
            logger.error(f"获取估值区间失败：{e}")
            return {}

    def get_dividend_yield(
        self,
        symbol: str,
        current_price: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        计算股票股息率（近 12 个月现金分红 / 当前股价）。

        数据源：巨潮资讯 `stock_dividend_cninfo`（个股历史分红明细）+ 新浪 `stock_zh_a_daily`（获取当前股价）。

        Args:
            symbol: 股票代码（6 位，如 "600000"）
            current_price: 当前股价（可选）。传入可省一次接口调用；不传则自动拉最新收盘价。

        Returns:
            {
                "symbol": 股票代码,
                "dividend_yield_pct": 股息率（%），无分红或数据缺失时为 0.0,
                "cash_per_share": 近 12 个月每股现金分红（元）,
                "current_price": 用于计算的股价（元）,
                "dividend_count_12m": 近 12 个月的现金分红笔数,
                "latest_ex_date": 最近一次除权日（YYYY-MM-DD 字符串），无则 None,
            }

        计算口径：
            - 拉 `stock_dividend_cninfo(symbol)` 拿全部分红明细
            - 筛除权日在最近 12 个月内的记录
            - `每股现金分红 = 派息比例 / 10`（"派息比例"是"每 10 股派 X 元"）
            - `股息率 = sum(每股现金分红) / current_price × 100`

        注：当前不走本地缓存（akshare `stock_value_em` 不含股息率字段），直接走原逻辑。
        """
        try:
            df = ak.stock_dividend_cninfo(symbol=symbol)
            if df is None or df.empty:
                logger.debug(f"股票 {symbol} 无分红历史")
                return {
                    "symbol": symbol,
                    "dividend_yield_pct": 0.0,
                    "cash_per_share": 0.0,
                    "current_price": current_price or 0.0,
                    "dividend_count_12m": 0,
                    "latest_ex_date": None,
                }

            # 除权日必须存在（现金分红才有意义）；转成 datetime
            df = df.copy()
            df["除权日"] = pd.to_datetime(df["除权日"], errors="coerce")
            df = df.dropna(subset=["除权日"])

            # 筛近 12 个月
            from datetime import datetime, timedelta
            cutoff = datetime.now() - timedelta(days=365)
            recent = df[df["除权日"] >= cutoff]

            # 派息比例可能为 NaN（纯送股/转增）→ 0
            recent = recent.copy()
            recent["派息比例"] = pd.to_numeric(recent["派息比例"], errors="coerce").fillna(0.0)

            cash_per_10_shares_total = float(recent["派息比例"].sum())  # 每 10 股累计派息
            cash_per_share = cash_per_10_shares_total / 10.0             # 每股累计派息

            # 当前股价：不传则自动拉
            if current_price is None or current_price <= 0:
                current_price = self._fetch_latest_close(symbol)

            if not current_price or current_price <= 0:
                return {
                    "symbol": symbol,
                    "dividend_yield_pct": 0.0,
                    "cash_per_share": cash_per_share,
                    "current_price": 0.0,
                    "dividend_count_12m": len(recent),
                    "latest_ex_date": None,
                    "error": "无法获取当前股价",
                }

            dividend_yield_pct = cash_per_share / current_price * 100 if cash_per_share > 0 else 0.0

            latest_ex_date = None
            if not recent.empty:
                latest_ex_date = recent["除权日"].max().strftime("%Y-%m-%d")

            logger.debug(
                f"股票 {symbol} 股息率：{dividend_yield_pct:.2f}%"
                f"（近12月每股现金分红 {cash_per_share:.4f} 元 / 股价 {current_price:.2f}）"
            )
            return {
                "symbol": symbol,
                "dividend_yield_pct": round(dividend_yield_pct, 3),
                "cash_per_share": round(cash_per_share, 4),
                "current_price": round(float(current_price), 3),
                "dividend_count_12m": int(len(recent)),
                "latest_ex_date": latest_ex_date,
            }

        except Exception as e:
            logger.error(f"计算股票 {symbol} 股息率失败：{e}")
            return {
                "symbol": symbol,
                "dividend_yield_pct": 0.0,
                "cash_per_share": 0.0,
                "current_price": current_price or 0.0,
                "dividend_count_12m": 0,
                "latest_ex_date": None,
                "error": str(e),
            }

    def _fetch_latest_close(self, symbol: str) -> float:
        """拉当前最新收盘价（新浪源，稳定）。"""
        try:
            sina_symbol = ("sh" if symbol.startswith(("60", "68", "9")) else "sz") + symbol
            df = ak.stock_zh_a_daily(symbol=sina_symbol, adjust="qfq")
            if df is None or df.empty:
                return 0.0
            return float(df.iloc[-1]["close"])
        except Exception as e:
            logger.warning(f"拉股票 {symbol} 最新收盘价失败：{e}")
            return 0.0