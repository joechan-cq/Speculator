"""
Valuation Data Service
估值分析服务 - 提供股票估值指标与 DCF 计算
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class ValuationDataService:
    """估值数据服务"""
    
    def __init__(self):
        """初始化估值数据服务"""
        pass
    
    def get_stock_pe_pb(self, symbol: str) -> pd.DataFrame:
        """
        获取股票 PE/PB 数据（使用同花顺 iFinD 数据源）
        
        Args:
            symbol: 股票代码（如 "000001"）
        
        Returns:
            PE/PB 数据 DataFrame
            
        数据字段示例:
            - 市盈率（PE）
            - 市净率（PB）
            - 市盈率（TTM）
            - 市净率（MRQ）
        """
        try:
            # 尝试使用同花顺数据源
            df = ak.stock_profile_cninfo(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 基础数据为空")
                return pd.DataFrame()
            
            # 从基础数据中提取估值信息
            result = pd.DataFrame([{
                '市盈率': df.iloc[0].get('市盈率', 0),
                '市净率': df.iloc[0].get('市净率', 0),
                '市盈率 TTM': df.iloc[0].get('市盈率 TTM', 0),
                '市净率 MRQ': df.iloc[0].get('市净率 MRQ', 0),
            }])
            
            logger.info(f"获取股票 {symbol} PE/PB 成功")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} PE/PB 失败：{e}")
            # 如果同花顺失败，尝试使用乐咕乐股数据
            try:
                # 乐咕乐股提供市场平均 PE/PB
                df = ak.stock_market_pe_lg(symbol='上证')
                if df is not None and not df.empty:
                    result = pd.DataFrame([{
                        '市盈率': df.iloc[-1].get('市盈率', 0),
                        '市净率': df.iloc[-1].get('市净率', 0),
                    }])
                    logger.info(f"使用乐咕乐股获取 {symbol} PE/PB 成功（市场平均）")
                    return result
            except Exception as e2:
                logger.error(f"乐咕乐股获取 PE/PB 也失败：{e2}")
            
            return pd.DataFrame()
    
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
            pe_pb_df = self.get_stock_pe_pb(symbol)
            
            if pe_pb_df.empty:
                return {}
            
            latest = pe_pb_df.iloc[0]
            
            valuation = {
                "pe": float(latest.get("市盈率", 0)),
                "pe_ttm": float(latest.get("市盈率 TTM", 0)),
                "pb": float(latest.get("市净率", 0)),
                "ps": float(latest.get("市销率", 0)) if "市销率" in latest.index else 0,
                "peg": float(latest.get("PEG", 0)) if "PEG" in latest.index else 0,
            }
            
            logger.info(f"获取股票 {symbol} 估值指标成功")
            return valuation
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值指标失败：{e}")
            return {}
    
    def get_pe_history(
        self,
        symbol: str,
        years: int = 5
    ) -> pd.DataFrame:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            years: 年数
        
        Returns:
            历史 PE DataFrame
        """
        try:
            # 使用同花顺数据源获取历史估值
            df = ak.stock_financial_analysis_indicator(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 财务指标数据为空")
                return pd.DataFrame()
            
            # 提取市盈率相关列
            pe_columns = [col for col in df.columns if '市盈率' in col or 'PE' in col.upper()]
            if not pe_columns:
                logger.warning(f"股票 {symbol} 没有市盈率历史数据")
                return pd.DataFrame()
            
            # 取最近 years 年数据
            df = df.head(years * 4)  # 季度数据
            
            logger.info(f"获取股票 {symbol} 历史 PE 成功，共 {len(df)} 条记录")
            return df[pe_columns]
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return pd.DataFrame()
    
    def calculate_pe_percentile(
        self,
        symbol: str,
        years: int = 5
    ) -> Dict[str, float]:
        """
        计算当前 PE 在历史中的分位点
        
        Args:
            symbol: 股票代码
            years: 历史年数
        
        Returns:
            分位点字典
        """
        try:
            pe_history = self.get_pe_history(symbol, years)
            
            if pe_history.empty:
                return {}
            
            current_pe = float(pe_history.iloc[0].get("市盈率", 0))
            
            if current_pe <= 0:
                return {}
            
            # 计算分位点
            historical_pe = pe_history["市盈率"].dropna()
            
            if len(historical_pe) == 0:
                return {}
            
            percentile = (historical_pe < current_pe).mean() * 100
            
            result = {
                "current_pe": current_pe,
                "percentile": percentile,
                "pe_min": float(historical_pe.min()),
                "pe_max": float(historical_pe.max()),
                "pe_median": float(historical_pe.median()),
                "pe_mean": float(historical_pe.mean()),
            }
            
            logger.info(f"股票 {symbol} 当前 PE 分位点：{percentile:.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算 PE 分位点失败：{e}")
            return {}
    
    def get_industry_valuation(
        self,
        industry_name: str
    ) -> pd.DataFrame:
        """
        获取行业估值数据
        
        Args:
            industry_name: 行业名称
        
        Returns:
            行业估值 DataFrame
        """
        try:
            df = ak.stock_board_industry_pe_em(symbol=industry_name)
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} 估值数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取行业 {industry_name} 估值成功")
            return df
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 估值失败：{e}")
            return pd.DataFrame()
    
    def compare_with_industry(
        self,
        symbol: str,
        industry_name: str
    ) -> Dict[str, Any]:
        """
        对比股票与行业估值
        
        Args:
            symbol: 股票代码
            industry_name: 行业名称
        
        Returns:
            估值对比字典
        """
        try:
            # 获取股票估值
            stock_valuation = self.get_stock_valuation(symbol)
            
            # 获取行业估值
            industry_valuation = self.get_industry_valuation(industry_name)
            
            if not stock_valuation or industry_valuation.empty:
                return {}
            
            industry_pe = float(industry_valuation.iloc[0].get("市盈率", 0))
            industry_pb = float(industry_valuation.iloc[0].get("市净率", 0))
            
            comparison = {
                "stock_pe": stock_valuation.get("pe", 0),
                "industry_pe": industry_pe,
                "pe_ratio": stock_valuation.get("pe", 0) / industry_pe if industry_pe > 0 else 0,
                
                "stock_pb": stock_valuation.get("pb", 0),
                "industry_pb": industry_pb,
                "pb_ratio": stock_valuation.get("pb", 0) / industry_pb if industry_pb > 0 else 0,
                
                "undervalued": stock_valuation.get("pe", 0) < industry_pe,
            }
            
            logger.info(f"股票 {symbol} PE 相对行业比值：{comparison['pe_ratio']:.2f}")
            return comparison
            
        except Exception as e:
            logger.error(f"估值对比失败：{e}")
            return {}
    
    def calculate_dcf(
        self,
        symbol: str,
        free_cash_flow: float,
        growth_rate: float = 0.15,
        discount_rate: float = 0.10,
        terminal_growth: float = 0.03,
        shares_outstanding: float = None,
        projection_years: int = 5
    ) -> Dict[str, Any]:
        """
        计算 DCF（现金流折现）估值
        
        Args:
            symbol: 股票代码
            free_cash_flow: 自由现金流（亿元）
            growth_rate: 预期增长率（默认 15%）
            discount_rate: 折现率（默认 10%）
            terminal_growth: 永续增长率（默认 3%）
            shares_outstanding: 总股本（亿股）
            projection_years: 预测年数（默认 5 年）
        
        Returns:
            DCF 估值结果
        """
        try:
            # 预测未来现金流
            projected_cf = []
            for year in range(1, projection_years + 1):
                cf = free_cash_flow * (1 + growth_rate) ** year
                projected_cf.append(cf)
            
            # 计算现值
            pv_list = []
            for year, cf in enumerate(projected_cf, 1):
                pv = cf / (1 + discount_rate) ** year
                pv_list.append(pv)
            
            sum_pv = sum(pv_list)
            
            # 计算终值
            terminal_cf = projected_cf[-1] * (1 + terminal_growth)
            terminal_value = terminal_cf / (discount_rate - terminal_growth)
            pv_terminal = terminal_value / (1 + discount_rate) ** projection_years
            
            # 企业价值
            enterprise_value = sum_pv + pv_terminal
            
            # 每股价值
            if shares_outstanding and shares_outstanding > 0:
                value_per_share = enterprise_value / shares_outstanding
            else:
                # 尝试从数据源获取股本
                try:
                    df = ak.stock_individual_info_em(symbol=symbol)
                    if not df.empty:
                        if '总股本' in df['项目'].values:
                            shares_str = df[df['项目'] == '总股本']['值'].iloc[0]
                            shares_outstanding = float(shares_str.replace('亿股', ''))
                            value_per_share = enterprise_value / shares_outstanding
                        else:
                            value_per_share = None
                    else:
                        value_per_share = None
                except Exception:
                    value_per_share = None
            
            result = {
                "enterprise_value": enterprise_value,
                "sum_pv_projected_cf": sum_pv,
                "pv_terminal_value": pv_terminal,
                "terminal_value": terminal_value,
                "value_per_share": value_per_share,
                "assumptions": {
                    "growth_rate": growth_rate,
                    "discount_rate": discount_rate,
                    "terminal_growth": terminal_growth,
                    "projection_years": projection_years
                }
            }
            
            logger.info(f"DCF 估值完成，企业价值：{enterprise_value:.2f} 亿元")
            return result
            
        except Exception as e:
            logger.error(f"DCF 估值计算失败：{e}")
            return {}
    
    def get_valuation_range(
        self,
        symbol: str,
        method: str = "pe"
    ) -> Dict[str, float]:
        """
        获取估值区间（基于历史分位点）
        
        Args:
            symbol: 股票代码
            method: 估值方法（pe/pb/ps）
        
        Returns:
            估值区间字典
        """
        try:
            pe_percentile = self.calculate_pe_percentile(symbol, years=5)
            
            if not pe_percentile:
                return {}
            
            # 根据分位点判断估值水平
            percentile = pe_percentile["percentile"]
            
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
            
            logger.info(f"股票 {symbol} 估值水平：{level}（{percentile:.1f}%分位）")
            return result
            
        except Exception as e:
            logger.error(f"获取估值区间失败：{e}")
            return {}
    
    def calculate_graham_number(
        self,
        symbol: str,
        eps: float = None,
        bvps: float = None
    ) -> Optional[float]:
        """
        计算格雷厄姆数（合理估值）
        
        Args:
            symbol: 股票代码
            eps: 每股收益（可选）
            bvps: 每股净资产（可选）
        
        Returns:
            格雷厄姆数
        """
        try:
            # 如果没有提供 EPS 和 BVPS，尝试从数据源获取
            if eps is None or bvps is None:
                try:
                    df = ak.stock_financial_analysis_indicator_em(symbol=symbol)
                    if not df.empty:
                        if eps is None and '基本每股收益' in df.columns:
                            eps = float(df.iloc[0]['基本每股收益'])
                        if bvps is None and '每股净资产' in df.columns:
                            bvps = float(df.iloc[0]['每股净资产'])
                except Exception:
                    return None
            
            if eps is None or bvps is None or eps <= 0 or bvps <= 0:
                return None
            
            # 格雷厄姆数 = sqrt(22.5 * EPS * BVPS)
            graham_number = np.sqrt(22.5 * eps * bvps)
            
            logger.info(f"股票 {symbol} 格雷厄姆数：{graham_number:.2f}")
            return graham_number
            
        except Exception as e:
            logger.error(f"计算格雷厄姆数失败：{e}")
            return None
