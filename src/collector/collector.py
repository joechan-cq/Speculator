"""
新闻采集器
"""
import akshare as ak
import pandas as pd
from datetime import datetime
from typing import List, Optional
from src.storage import Database
from .storage import NewsStorage
from .news_models import NewsItem
from src.monitor import get_collector_logger

# 获取日志记录器
logger = get_collector_logger()


class NewsCollector:
    """新闻采集器"""
    
    def __init__(self, db_path: str = "data/news.db"):
        """
        初始化采集器
        
        Args:
            db_path: 数据库路径
        """
        logger.info(f"初始化新闻采集器，数据库路径：{db_path}")
        self.db = Database(db_path)
        self.storage = NewsStorage(self.db)
        self.storage.init()  # 初始化表结构
        logger.info("数据库表结构初始化完成")
    
    def collect_stock_news(self, stock_code: str, stock_name: str = None) -> dict:
        """
        采集个股新闻
        
        Args:
            stock_code: 股票代码（如：600519）
            stock_name: 股票名称（可选）
            
        Returns:
            dict: 采集结果统计
        """
        logger.info(f"开始采集股票新闻：{stock_code} ({stock_name or '未知'})")
        
        try:
            # 调用 AKShare 接口
            df = ak.stock_news_em(symbol=stock_code)
            
            if df.empty:
                logger.warning(f"未获取到 {stock_code} 的新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}
            
            # 转换为 NewsItem 列表
            news_list = self._parse_dataframe(df, 'stock', stock_code, stock_name or stock_code)
            
            # 存储到数据库
            result = self.storage.insert_news(news_list)
            
            # 记录日志
            self.storage.log_collection(
                source='eastmoney',
                news_type='stock',
                target_code=stock_code,
                stats=result
            )
            
            logger.info(f"采集完成：共 {result['total']} 条，新增 {result['inserted']} 条，重复 {result['duplicate']} 条")
            
            return result
            
        except Exception as e:
            logger.error(f"采集失败：{e}", exc_info=True)
            # 记录错误日志
            self.storage.log_collection(
                source='eastmoney',
                news_type='stock',
                target_code=stock_code,
                stats={'total': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def collect_sector_news(self, sector_name: str) -> dict:
        """
        采集板块新闻
        
        Args:
            sector_name: 板块名称（如：半导体）
            
        Returns:
            dict: 采集结果统计
        """
        logger.info(f"开始采集板块新闻：{sector_name}")
        
        try:
            # 调用 AKShare 接口
            df = ak.stock_news_em(symbol=sector_name)
            
            if df.empty:
                logger.warning(f"未获取到 {sector_name} 的新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}
            
            # 转换为 NewsItem 列表
            news_list = self._parse_dataframe(df, 'sector', sector_name, sector_name)
            
            # 存储到数据库
            result = self.storage.insert_news(news_list)
            
            # 记录日志
            self.storage.log_collection(
                source='eastmoney',
                news_type='sector',
                target_code=sector_name,
                stats=result
            )
            
            logger.info(f"采集完成：共 {result['total']} 条，新增 {result['inserted']} 条，重复 {result['duplicate']} 条")
            
            return result
            
        except Exception as e:
            logger.error(f"采集失败：{e}", exc_info=True)
            self.storage.log_collection(
                source='eastmoney',
                news_type='sector',
                target_code=sector_name,
                stats={'total': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def collect_market_news(self) -> dict:
        """
        采集市场新闻
        
        Returns:
            dict: 采集结果统计
        """
        logger.info("开始采集市场新闻")
        
        try:
            # 调用财新市场新闻接口
            df = ak.stock_news_main_cx()
            
            if df.empty:
                logger.warning("未获取到市场新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}
            
            # 转换为 NewsItem 列表
            news_list = self._parse_market_dataframe(df)
            
            # 存储到数据库
            result = self.storage.insert_news(news_list)
            
            # 记录日志
            self.storage.log_collection(
                source='caixin',
                news_type='market',
                target_code='all',
                stats=result
            )
            
            logger.info(f"采集完成：共 {result['total']} 条，新增 {result['inserted']} 条，重复 {result['duplicate']} 条")
            
            return result
            
        except Exception as e:
            logger.error(f"采集失败：{e}", exc_info=True)
            self.storage.log_collection(
                source='caixin',
                news_type='market',
                target_code='all',
                stats={'total': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def batch_collect_stocks(self, stock_list: List[tuple]) -> dict:
        """
        批量采集股票新闻
        
        Args:
            stock_list: 股票列表 [(code, name), ...]
            
        Returns:
            dict: 采集结果统计
        """
        logger.info(f"开始批量采集 {len(stock_list)} 只股票")
        
        total_stats = {'total': 0, 'inserted': 0, 'duplicate': 0}
        
        for stock_code, stock_name in stock_list:
            try:
                result = self.collect_stock_news(stock_code, stock_name)
                total_stats['total'] += result['total']
                total_stats['inserted'] += result['inserted']
                total_stats['duplicate'] += result['duplicate']
            except Exception as e:
                logger.error(f"{stock_code} 采集失败：{e}")
                total_stats['total'] += 1
                total_stats['error'] = total_stats.get('error', 0) + 1
        
        logger.info(f"批量采集完成：共 {total_stats['total']} 条，新增 {total_stats['inserted']} 条")
        
        return total_stats
    
    def _parse_dataframe(self, df: pd.DataFrame, news_type: str, 
                        target_code: str, target_name: str) -> List[NewsItem]:
        """
        将 DataFrame 转换为 NewsItem 列表
        
        Args:
            df: AKShare 返回的 DataFrame
            news_type: 新闻类型
            target_code: 目标代码
            target_name: 目标名称
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                news = NewsItem.from_akshare(
                    row=row.to_dict(),
                    news_type=news_type,
                    target_code=target_code,
                    target_name=target_name
                )
                news_list.append(news)
            except Exception as e:
                logger.warning(f"解析新闻失败：{e}")
                continue
        
        return news_list
    
    def _parse_market_dataframe(self, df: pd.DataFrame) -> List[NewsItem]:
        """
        解析市场新闻 DataFrame（财新源）
        
        Args:
            df: AKShare 返回的 DataFrame（列：tag, summary, url）
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                # 从 URL 中提取时间戳（如果有）
                publish_time = datetime.now()
                url = row.get('url', '')
                if url and '2026-' in url:
                    try:
                        # 从 URL 中提取日期，如 2026-04-21
                        date_str = url.split('2026-')[1].split('/')[0]
                        publish_time = datetime.strptime(f'2026-{date_str}', '%Y-%m-%d')
                    except:
                        pass
                
                news = NewsItem(
                    title=row.get('summary', ''),
                    content=row.get('summary', ''),
                    source=row.get('tag', '财新'),
                    url=url,
                    publish_time=publish_time,
                    news_type='market',
                    target_code='all',
                    target_name='市场',
                    keywords=[]
                )
                news_list.append(news)
            except Exception as e:
                logger.warning(f"解析市场新闻失败：{e}")
                continue
        
        return news_list
    
    def get_stock_news(self, stock_code: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        获取股票新闻
        
        Args:
            stock_code: 股票代码
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            List[dict]: 新闻列表
        """
        return self.storage.query_by_stock(stock_code, days, limit)
    
    def get_sector_news(self, sector_name: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        获取板块新闻
        
        Args:
            sector_name: 板块名称
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            List[dict]: 新闻列表
        """
        return self.storage.query_by_sector(sector_name, days, limit)
    
    def get_market_news(self, days: int = 7, limit: int = 100) -> List[dict]:
        """
        获取市场新闻
        
        Args:
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            List[dict]: 新闻列表
        """
        return self.storage.query_market_news(days, limit)
    
    def get_stats(self) -> dict:
        """
        获取统计信息
        
        Returns:
            dict: 统计信息
        """
        return {
            'total_count': self.storage.get_total_count(),
            'today_count': self.storage.get_today_count()
        }
    
    def close(self):
        """关闭数据库连接"""
        self.db.close()
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()
