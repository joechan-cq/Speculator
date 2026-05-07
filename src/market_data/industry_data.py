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
    
    def get_industry_list(self, industry_type: str = "sw") -> pd.DataFrame:
        """
        获取行业板块列表
        
        Args:
            industry_type: 行业分类标准
                - "sw": 申万行业分类
                - "zjw": 证监会行业分类
        
        Returns:
            行业列表 DataFrame
            
        数据字段示例:
            - 板块代码、板块名称
            - 涨跌幅、涨跌额
            - 成交量、成交额
        """
        try:
            if industry_type == "sw":
                # 申万行业分类
                df = ak.stock_board_industry_name_em()
            elif industry_type == "zjw":
                # 证监会行业分类
                df = ak.stock_board_industry_name_em()
            else:
                logger.warning(f"未知的行业分类标准：{industry_type}，使用默认 sw")
                df = ak.stock_board_industry_name_em()
            
            if df is None or df.empty:
                logger.warning("行业板块列表数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取行业列表成功，共 {len(df)} 个行业")
            return df
            
        except Exception as e:
            logger.error(f"获取行业列表失败：{e}")
            return pd.DataFrame()
    
    def get_industry_quote(self, industry_name: str) -> pd.DataFrame:
        """
        获取行业实时行情（多数据源容错）
        
        Args:
            industry_name: 行业名称（如 "银行"、"新能源"）
        
        Returns:
            行业行情 DataFrame
            
        数据字段示例:
            - 最新价、涨跌幅、涨跌额
            - 成交量、成交额
            - 领涨股、领跌股
        """
        # 尝试东方财富
        try:
            df = ak.stock_board_industry_em(symbol=industry_name)
            
            if df is not None and not df.empty:
                logger.info(f"获取行业 {industry_name} 行情成功（东方财富）")
                return df
        except Exception as e:
            logger.warning(f"东方财富获取行业行情失败，切换到同花顺：{e}")
        
        # 尝试同花顺
        try:
            df_all = ak.stock_board_industry_summary_ths()
            if df_all is None or df_all.empty:
                logger.warning(f"行业 {industry_name} 行情数据为空")
                return pd.DataFrame()
            
            # 查找匹配的行业
            df = df_all[df_all['板块'].str.contains(industry_name, na=False)]
            
            if df.empty:
                logger.warning(f"未找到行业 {industry_name}")
                return pd.DataFrame()
            
            logger.info(f"获取行业 {industry_name} 行情成功（同花顺）")
            return df
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 行情失败：{e}")
            return pd.DataFrame()
    
    def get_industry_constituents(self, industry_name: str) -> pd.DataFrame:
        """
        获取行业成分股列表
        
        Args:
            industry_name: 行业名称
        
        Returns:
            成分股列表 DataFrame
            
        数据字段示例:
            - 股票代码、股票名称
            - 最新价、涨跌幅
            - 成交量、成交额
        """
        try:
            df = ak.stock_board_industry_cons_em(symbol=industry_name)
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} 成分股数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取行业 {industry_name} 成分股成功，共 {len(df)} 只股票")
            return df
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 成分股失败：{e}")
            return pd.DataFrame()
    
    def get_industry_pe(self, industry_name: str) -> pd.DataFrame:
        """
        获取行业市盈率（PE）
        
        Args:
            industry_name: 行业名称
        
        Returns:
            行业 PE 数据 DataFrame
            
        数据字段示例:
            - 市盈率（PE）
            - 市净率（PB）
            - 历史 PE 分位点
        """
        try:
            df = ak.stock_board_industry_pe_em(symbol=industry_name)
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} PE 数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取行业 {industry_name} PE 成功")
            return df
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} PE 失败：{e}")
            return pd.DataFrame()
    
    def get_industry_fund_flow(self, industry_name: str) -> pd.DataFrame:
        """
        获取行业资金流向
        
        Args:
            industry_name: 行业名称
        
        Returns:
            行业资金流 DataFrame
            
        数据字段示例:
            - 主力净流入
            - 超大单流入
            - 大单流入
            - 中单流入
            - 小单流入
        """
        try:
            df = ak.stock_fund_flow_industry(symbol=industry_name)
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} 资金流数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取行业 {industry_name} 资金流成功")
            return df
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 资金流失败：{e}")
            return pd.DataFrame()
    
    def get_industry_rank(self, rank_type: str = "rise") -> pd.DataFrame:
        """
        获取行业板块排行榜
        
        Args:
            rank_type: 排行榜类型
                - "rise": 涨幅榜
                - "fall": 跌幅榜
                - "fund_flow": 资金流入榜
        
        Returns:
            行业排行榜 DataFrame
            
        数据字段示例:
            - 行业名称、行业指数
            - 涨跌幅、涨跌额
            - 成交量、成交额
        """
        try:
            # 获取行业资金流数据（包含涨跌幅）
            df = ak.stock_fund_flow_industry()
            
            if df is None or df.empty:
                logger.warning("行业板块数据为空")
                return pd.DataFrame()
            
            # 根据类型排序
            if rank_type == "rise":
                # 涨幅榜
                result = df.nlargest(50, '行业 - 涨跌幅')
            elif rank_type == "fall":
                # 跌幅榜
                result = df.nsmallest(50, '行业 - 涨跌幅')
            elif rank_type == "fund_flow":
                # 资金流入榜
                result = df.nlargest(50, '净额')
            else:
                logger.warning(f"未知的排行榜类型：{rank_type}，使用涨幅榜")
                result = df.nlargest(50, '行业 - 涨跌幅')
            
            logger.info(f"获取行业{rank_type}榜成功，共 {len(result)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业板块排行榜失败：{e}")
            return pd.DataFrame()
    
    def get_industry_fund_flow_rank(self) -> pd.DataFrame:
        """
        获取行业资金流排行榜
        
        Returns:
            行业资金流排行榜 DataFrame
            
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
                return pd.DataFrame()
            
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
            
            logger.info(f"获取行业资金流排行榜成功，共 {len(df)} 个行业")
            return df
            
        except Exception as e:
            logger.error(f"获取行业资金流排行榜失败：{e}")
            return pd.DataFrame()
    
    def _get_industry_rank_backup(self) -> pd.DataFrame:
        """
        备用数据源获取行业数据
        
        Returns:
            行业数据 DataFrame
        """
        # 备用源：同花顺行业数据（只有名称和代码，没有涨跌幅）
        try:
            logger.info("尝试从同花顺获取行业数据（备用源）...")
            df = ak.stock_board_industry_name_ths()
            
            if df is not None and not df.empty:
                logger.info(f"同花顺数据获取成功，共 {len(df)} 个行业（无涨跌幅数据）")
                # 标准化列名
                if 'name' in df.columns:
                    df = df.rename(columns={'name': '行业名称', 'code': '板块代码'})
                return df
            
        except Exception as e:
            logger.warning(f"同花顺数据获取失败：{e}")
        
        logger.error("所有备用数据源均获取失败")
        return pd.DataFrame()
    
    def get_stock_industry(self, symbol: str) -> Optional[str]:
        """
        获取股票所属行业
        
        Args:
            symbol: 股票代码
        
        Returns:
            行业名称
        """
        try:
            # 获取股票基本信息
            df = ak.stock_individual_info_em(symbol=symbol)
            
            if df is None or df.empty:
                return None
            
            # 查找行业信息
            if '行业' in df['项目'].values:
                industry = df[df['项目'] == '行业']['值'].iloc[0]
                logger.info(f"股票 {symbol} 所属行业：{industry}")
                return industry
            
            return None
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 所属行业失败：{e}")
            return None
    
    def get_industry_kline(
        self,
        industry_name: str,
        period: str = "daily",
        days: int = 100
    ) -> pd.DataFrame:
        """
        获取行业指数 K 线数据
        
        Args:
            industry_name: 行业名称
            period: 周期（daily/weekly/monthly）
            days: 获取天数
        
        Returns:
            行业指数 K 线 DataFrame
        """
        try:
            # 获取行业历史行情
            df = ak.stock_board_industry_hist_em(
                symbol=industry_name,
                period=period
            )
            
            if df is None or df.empty:
                logger.warning(f"行业 {industry_name} K 线数据为空")
                return pd.DataFrame()
            
            # 统一列名
            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "收盘": "close",
                "最高": "high",
                "最低": "low",
                "成交量": "volume",
                "成交额": "amount"
            })
            
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"])
                df = df.set_index("date")
            
            logger.info(f"获取行业 {industry_name} K 线成功，共 {len(df)} 条记录")
            return df.tail(days)
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} K 线失败：{e}")
            return pd.DataFrame()
    
    def get_industry_comparison(self, industry_names: List[str]) -> pd.DataFrame:
        """
        获取多个行业的对比数据
        
        Args:
            industry_names: 行业名称列表
        
        Returns:
            行业对比数据 DataFrame
        """
        try:
            comparison_data = []
            
            for industry_name in industry_names:
                quote = self.get_industry_quote(industry_name)
                pe_data = self.get_industry_pe(industry_name)
                
                if not quote.empty:
                    row = {
                        "industry_name": industry_name,
                        "latest_price": quote.iloc[0].get("最新价", 0),
                        "change_percent": quote.iloc[0].get("涨跌幅", 0),
                        "volume": quote.iloc[0].get("成交量", 0),
                        "turnover": quote.iloc[0].get("成交额", 0),
                    }
                    
                    if not pe_data.empty:
                        row["pe"] = pe_data.iloc[0].get("市盈率", 0)
                        row["pb"] = pe_data.iloc[0].get("市净率", 0)
                    
                    comparison_data.append(row)
            
            df = pd.DataFrame(comparison_data)
            logger.info(f"获取 {len(comparison_data)} 个行业对比数据成功")
            return df
            
        except Exception as e:
            logger.error(f"获取行业对比数据失败：{e}")
            return pd.DataFrame()
    
    def analyze_industry_position(
        self,
        industry_name: str,
        stock_symbol: str
    ) -> Dict[str, Any]:
        """
        分析股票在行业中的位置
        
        Args:
            industry_name: 行业名称
            stock_symbol: 股票代码
        
        Returns:
            行业位置分析字典
        """
        try:
            # 获取成分股
            constituents = self.get_industry_constituents(industry_name)
            
            if constituents.empty:
                return {}
            
            # 计算行业平均指标
            avg_change = constituents["涨跌幅"].mean()
            avg_volume = constituents["成交量"].mean()
            
            # 获取股票在成分股中的表现
            stock_data = constituents[constituents["代码"] == stock_symbol]
            
            if stock_data.empty:
                return {}
            
            stock_change = stock_data["涨跌幅"].iloc[0]
            stock_volume = stock_data["成交量"].iloc[0]
            
            analysis = {
                "industry_name": industry_name,
                "stock_symbol": stock_symbol,
                "stock_change": stock_change,
                "industry_avg_change": avg_change,
                "outperform": stock_change > avg_change,
                "stock_volume": stock_volume,
                "industry_avg_volume": avg_volume,
                "total_stocks": len(constituents),
                "stock_rank": self._get_stock_rank(constituents, stock_symbol)
            }
            
            logger.info(f"股票 {stock_symbol} 在行业 {industry_name} 中排名第 {analysis['stock_rank']}")
            return analysis
            
        except Exception as e:
            logger.error(f"分析行业位置失败：{e}")
            return {}
    
    def _get_stock_rank(
        self,
        constituents: pd.DataFrame,
        stock_symbol: str
    ) -> int:
        """
        获取股票在行业中的排名（按涨跌幅）
        
        Args:
            constituents: 成分股数据
            stock_symbol: 股票代码
        
        Returns:
            排名（1 表示最好）
        """
        try:
            if "涨跌幅" not in constituents.columns:
                return 0
            
            # 按涨跌幅排序
            sorted_df = constituents.sort_values(
                by="涨跌幅",
                ascending=False
            )
            
            # 获取排名
            stock_index = sorted_df[sorted_df["代码"] == stock_symbol].index
            if len(stock_index) > 0:
                return stock_index[0] + 1
            
            return 0
            
        except Exception:
            return 0
