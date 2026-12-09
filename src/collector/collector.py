"""
新闻采集器

支持采集以下类型的新闻：
- 个股新闻（支持东方财富数据源）
- 板块新闻（行业/概念板块）
- 市场新闻（财新、东方财富、CCTV、期货资讯）

提供批量采集、去重存储、采集日志等功能
"""
import akshare as ak
import pandas as pd
from datetime import datetime
from typing import List
from src.storage import Database
from .storage import NewsStorage
from .news_models import NewsItem
from src.monitor import get_collector_logger

# 获取日志记录器
logger = get_collector_logger()

# 支持的数据源（个股和板块新闻只支持东方财富）
SUPPORTED_NEWS_SOURCES = ['eastmoney']


class NewsCollector:
    """新闻采集器"""
    
    def __init__(self, db_path: str = "data/speculator.db"):
        """
        初始化采集器
        
        Args:
            db_path: 数据库路径
        """
        logger.debug(f"初始化新闻采集器，数据库路径：{db_path}")
        self.db = Database(db_path)
        self.storage = NewsStorage(self.db)
        self.storage.init()  # 初始化表结构
        logger.debug("数据库表结构初始化完成")
    
    def collect_stock_news(self, stock_code: str, stock_name: str = '') -> dict:
        """
        采集个股新闻（只支持东方财富数据源）
        
        Args:
            stock_code: 股票代码（如：600519）
            stock_name: 股票名称（可选）
            
        Returns:
            dict: 采集结果统计
        """
        logger.debug(f"开始采集股票新闻：{stock_code} ({stock_name or '未知'})，数据源：eastmoney")
        
        try:
            result = self._collect_stock_news_from_source(stock_code, stock_name, 'eastmoney')
            logger.debug(f"采集完成：共 {result['total']} 条，新增 {result['inserted']} 条，重复 {result['duplicate']} 条")
            return result
        except Exception as e:
            logger.error(f"采集失败：{e}", exc_info=True)
            raise

    def _collect_stock_news_from_source(self, stock_code: str, stock_name: str, source: str) -> dict:
        """
        从指定数据源采集股票新闻
        
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            source: 数据源（eastmoney）
            
        Returns:
            dict: 采集结果统计
        """
        try:
            # 目前只支持东方财富
            if source == 'eastmoney':
                try:
                    df = ak.stock_news_em(symbol=stock_code)
                except KeyError:
                    # AKShare stock_news_em 在部分股票上因响应字段缺失会抛 KeyError
                    logger.warning(f"stock_news_em 字段解析失败（{stock_code}），跳过本次采集")
                    return {'total': 0, 'inserted': 0, 'duplicate': 0}
            else:
                raise ValueError(f"不支持的股票新闻数据源：{source}，目前只支持 eastmoney")
            
            if df.empty:
                logger.warning(f"数据源 {source} 未获取到 {stock_code} 的新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}
            
            news_list = self._parse_dataframe(df, 'stock', stock_code, stock_name or stock_code, source)
            result = self.storage.insert_news(news_list)
            
            self.storage.save_collection_log(
                source=source,
                news_type='stock',
                target_code=stock_code,
                stats=result,
                status='success'
            )
            
            return result
            
        except Exception as e:
            self.storage.save_collection_log(
                source=source,
                news_type='stock',
                target_code=stock_code,
                stats={'total': 0, 'inserted': 0, 'duplicate': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def collect_sector_news(self, sector_name: str) -> dict:
        """
        采集板块新闻（只支持东方财富数据源）
        
        Args:
            sector_name: 板块名称（如：半导体）
            
        Returns:
            dict: 采集结果统计
        """
        logger.debug(f"开始采集板块新闻：{sector_name}，数据源：eastmoney")

        try:
            result = self._collect_sector_news_from_source(sector_name, 'eastmoney')
            logger.debug(f"采集完成：共 {result['total']} 条，新增 {result['inserted']} 条，重复 {result['duplicate']} 条")
            return result
        except Exception as e:
            logger.error(f"采集失败：{e}", exc_info=True)
            raise
    
    def _collect_sector_news_from_source(self, sector_name: str, source: str) -> dict:
        """
        从指定数据源采集板块新闻
        
        Args:
            sector_name: 板块名称
            source: 数据源
            
        Returns:
            dict: 采集结果统计
        """
        try:
            # 目前只支持东方财富
            if source == 'eastmoney':
                df = ak.stock_news_em(symbol=sector_name)
            else:
                raise ValueError(f"不支持的板块新闻数据源：{source}，目前只支持 eastmoney")
            
            if df.empty:
                logger.warning(f"数据源 {source} 未获取到 {sector_name} 的新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}
            
            news_list = self._parse_dataframe(df, 'sector', sector_name, sector_name, source)
            result = self.storage.insert_news(news_list)
            
            self.storage.save_collection_log(
                source=source,
                news_type='sector',
                target_code=sector_name,
                stats=result,
                status='success'
            )
            
            return result
            
        except Exception as e:
            self.storage.save_collection_log(
                source=source,
                news_type='sector',
                target_code=sector_name,
                stats={'total': 0, 'inserted': 0, 'duplicate': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def collect_market_news(self, sources: List[str] | None = None) -> dict:
        """
        采集市场新闻
        
        Args:
            sources: 数据源列表，如 ['caixin', 'sina']，默认使用 caixin
            
        Returns:
            dict: 采集结果统计
        """
        if sources is None:
            sources = ['caixin']
        
        logger.debug(f"开始采集市场新闻，数据源：{sources}")

        total_stats = {'total': 0, 'inserted': 0, 'duplicate': 0}
        errors = []

        for source in sources:
            try:
                result = self._collect_market_news_from_source(source)
                total_stats['total'] += result['total']
                total_stats['inserted'] += result['inserted']
                total_stats['duplicate'] += result['duplicate']
                logger.debug(f"数据源 {source} 采集完成：共 {result['total']} 条，新增 {result['inserted']} 条")
            except Exception as e:
                error_msg = f"数据源 {source} 采集失败：{e}"
                logger.error(error_msg, exc_info=True)
                errors.append(error_msg)

        if total_stats['total'] == 0 and errors:
            raise Exception(f"所有数据源均失败：{'；'.join(errors)}")

        logger.debug(f"采集完成：共 {total_stats['total']} 条，新增 {total_stats['inserted']} 条，重复 {total_stats['duplicate']} 条")
        
        return total_stats
    
    def _collect_market_news_from_source(self, source: str) -> dict:
        """
        从指定数据源采集市场新闻
        
        Args:
            source: 数据源（caixin/eastmoney_all/cctv/futures）
            
        Returns:
            dict: 采集结果统计
        """
        try:
            if source == 'caixin':
                df = ak.stock_news_main_cx()
            elif source == 'eastmoney_all':
                df = ak.stock_news_em(symbol='全部')
            elif source == 'cctv':
                df = ak.news_cctv()
            elif source == 'futures':
                df = ak.futures_news_shmet()
            else:
                raise ValueError(f"不支持的市场新闻数据源：{source}")

            if df.empty:
                logger.warning(f"数据源 {source} 未获取到市场新闻")
                return {'total': 0, 'inserted': 0, 'duplicate': 0}

            # 转换为 NewsItem 列表（各数据源字段适配）
            if source == 'caixin':
                news_list = self._parse_market_dataframe(df, source)
            elif source == 'futures':
                news_list = self._parse_futures_dataframe(df)
            elif source == 'cctv':
                news_list = self._parse_general_news_dataframe(df, source)
            else:
                news_list = self._parse_dataframe(df, 'market', 'all', '市场', source)
            
            # 存储到数据库
            result = self.storage.insert_news(news_list)
            
            # 记录日志
            self.storage.save_collection_log(
                source=source,
                news_type='market',
                target_code='all',
                stats=result,
                status='success'
            )
            
            return result
            
        except Exception as e:
            self.storage.save_collection_log(
                source=source,
                news_type='market',
                target_code='all',
                stats={'total': 0, 'inserted': 0, 'duplicate': 0, 'error': 1},
                status='failed',
                error_msg=str(e)
            )
            raise
    
    def collect_announcements(self, date: str, source: str = 'eastmoney') -> dict:
        """
        采集 date 当日沪深京 A 股交易所公告（全市场扫一遍）。

        Args:
            date: 公告日期，格式 'YYYYMMDD'（如 '20261208'）
            source: 数据源，当前只支持 'eastmoney' (ak.stock_notice_report)

        Returns:
            dict: {source, date, total, inserted, duplicate, by_importance, ...}

        Notes:
            - 一次调用返回全市场当日公告（约 1500-2000 条），内部走 akshare 20 批次，耗时约 10-15 秒
            - 重要性由 NewsItem.rule_importance 按关键词子串打档（1/2/3），不走 LLM
            - 单日只需调 1 次（盘后 17:00 后数据最全），不要分钟级轮询
        """
        logger.debug(f"开始采集交易所公告，date={date}, source={source}")
        try:
            if source == 'eastmoney':
                df = ak.stock_notice_report(symbol='全部', date=date)
            else:
                raise ValueError(f"不支持的公告数据源：{source}，目前只支持 eastmoney")

            if df is None or df.empty:
                logger.warning(f"公告采集返回为空：date={date}")
                return {
                    'source': source, 'date': date,
                    'total': 0, 'inserted': 0, 'duplicate': 0,
                    'by_importance': {1: 0, 2: 0, 3: 0},
                    'status': 'empty',
                }

            news_list: List[NewsItem] = []
            by_importance = {1: 0, 2: 0, 3: 0}
            for row in df.to_dict('records'):
                try:
                    item = NewsItem.from_announcement_em(row)
                    news_list.append(item)
                    by_importance[item.importance_level] = by_importance.get(item.importance_level, 0) + 1
                except Exception as parse_err:
                    logger.warning(f"公告解析失败：{parse_err} | row={row}")
                    continue

            result = self.storage.insert_news(news_list)
            logger.debug(
                f"公告采集完成：date={date}，总计 {result['total']}，新增 {result['inserted']}，"
                f"重复 {result['duplicate']}，重要性分布 {by_importance}"
            )
            return {
                'source': source, 'date': date,
                'total': result['total'], 'inserted': result['inserted'], 'duplicate': result['duplicate'],
                'by_importance': by_importance,
                'status': 'success',
            }
        except Exception as e:
            logger.error(f"公告采集失败：date={date}，{e}")
            raise

    def batch_collect_stocks(self, stock_list: List[tuple]) -> dict:
        """
        批量采集股票新闻
        
        Args:
            stock_list: 股票列表 [(code, name), ...]
            
        Returns:
            dict: 采集结果统计
        """
        logger.debug(f"开始批量采集 {len(stock_list)} 只股票")
        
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
        
        logger.debug(f"批量采集完成：共 {total_stats['total']} 条，新增 {total_stats['inserted']} 条")
        
        return total_stats
    
    def _parse_dataframe(self, df: pd.DataFrame, news_type: str, 
                        target_code: str, target_name: str, source: str = 'eastmoney') -> List[NewsItem]:
        """
        将 DataFrame 转换为 NewsItem 列表
        
        Args:
            df: AKShare 返回的 DataFrame
            news_type: 新闻类型
            target_code: 目标代码
            target_name: 目标名称
            source: 数据源
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                # 获取标题并检查是否为空
                title = row.get('title') or row.get('新闻标题') or ''
                if not title or str(title).strip() == '':
                    logger.warning(f"跳过空标题新闻：source={source}")
                    continue
                
                news = NewsItem.from_akshare(
                    row=row.to_dict(),
                    news_type=news_type,
                    target_code=target_code,
                    target_name=target_name,
                    source=source
                )
                news_list.append(news)
            except Exception as e:
                logger.warning(f"解析新闻失败：{e}")
                continue
        
        return news_list
    
    def _parse_market_dataframe(self, df: pd.DataFrame, source: str = 'caixin') -> List[NewsItem]:
        """
        解析市场新闻 DataFrame（财新源）
        
        Args:
            df: AKShare 返回的 DataFrame（列：tag, summary, url）
            source: 数据源
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                # 检查摘要（标题）是否为空
                summary = row.get('summary', '')
                if not summary or str(summary).strip() == '':
                    logger.warning(f"跳过空标题新闻：source={source}")
                    continue
                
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
                    title=str(row.get('summary', '')),
                    content=str(row.get('summary', '')),
                    source=str(row.get('tag', source)),
                    url=str(url),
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
    
    def _parse_futures_dataframe(self, df: pd.DataFrame) -> List[NewsItem]:
        """
        解析期货资讯 DataFrame（ak.futures_news_shmet）
        列：['发布时间', '内容']
        """
        news_list = []
        for _, row in df.iterrows():
            try:
                content = str(row.get('内容') or '').strip()
                if not content:
                    continue
                publish_time = datetime.now()
                raw_time = row.get('发布时间')
                if raw_time is not None:
                    try:
                        from datetime import datetime as _dt
                        converted = pd.Timestamp(raw_time).to_pydatetime()
                        if isinstance(converted, _dt):
                            publish_time = converted.replace(tzinfo=None)
                    except Exception:
                        pass
                news_list.append(NewsItem(
                    title=content[:100],
                    content=content,
                    source='futures',
                    url='',
                    publish_time=publish_time,
                    news_type='market',
                    target_code='all',
                    target_name='市场',
                    keywords=[],
                ))
            except Exception as e:
                logger.warning(f"解析期货资讯失败：{e}")
        return news_list

    def _parse_general_news_dataframe(self, df: pd.DataFrame, source: str) -> List[NewsItem]:
        """
        解析通用新闻 DataFrame（CCTV 等）
        
        Args:
            df: AKShare 返回的 DataFrame
            source: 数据源标识
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                # 尝试从不同列名获取标题和内容
                title = row.get('title') or row.get('新闻标题') or row.get('content') or row.get('新闻内容') or ''
                
                # 跳过空标题
                if not title or str(title).strip() == '':
                    logger.warning(f"跳过空标题新闻：source={source}")
                    continue
                
                content = row.get('content') or row.get('新闻内容') or title
                url = row.get('url') or row.get('链接') or ''
                
                # 尝试解析发布时间
                publish_time = datetime.now()
                time_str = row.get('date') or row.get('日期') or row.get('发布时间')
                if time_str:
                    try:
                        # 尝试多种时间格式
                        for fmt in ['%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%Y/%m/%d', '%Y%m%d']:
                            try:
                                publish_time = datetime.strptime(str(time_str)[:19], fmt)
                                break
                            except:
                                continue
                    except:
                        pass
                
                news = NewsItem(
                    title=str(title)[:200],
                    content=str(content)[:1000],
                    source=source,
                    url=url,
                    publish_time=publish_time,
                    news_type='market',
                    target_code='all',
                    target_name='市场',
                    keywords=[]
                )
                news_list.append(news)
            except Exception as e:
                logger.warning(f"解析通用新闻失败：{e}")
                continue
        
        return news_list
    
    def _parse_js_news_dataframe(self, df: pd.DataFrame) -> List[NewsItem]:
        """
        解析金十数据快讯
        
        Args:
            df: AKShare 返回的 DataFrame
            
        Returns:
            List[NewsItem]: 新闻列表
        """
        news_list = []
        
        for _, row in df.iterrows():
            try:
                title_val = row.get('title', '') or row.get('content', '')
                title_str = str(title_val)[:50] if title_val else ''
                
                news = NewsItem(
                    title=title_str,
                    content=str(row.get('content', '')),
                    source='金十数据',
                    url=str(row.get('url', '')),
                    publish_time=datetime.now(),
                    news_type='market',
                    target_code='all',
                    target_name='市场',
                    keywords=[]
                )
                news_list.append(news)
            except Exception as e:
                logger.warning(f"解析金十数据失败：{e}")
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
