"""
Smart News Tool
新闻查询工具 - 优先查本地已采集数据，当天无数据时自动 fallback 到外部 API 实时采集

合并了原 NewsTool（本地查询）与 NewsAPITool（实时采集）的功能。
仅保留三种查询类型：个股 / 板块 / 市场。
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List

from sqlalchemy import and_, or_

from ..base_tool import BaseTool
from ...storage.sqlalchemy_db import get_database
from ...storage.task import News
from ...collector.collector import NewsCollector
from ...monitor.logger import get_agent_logger
from config import get_config

logger = get_agent_logger()

_CONTENT_MAX = 300


def _to_str(value) -> str | None:
    """将 datetime / 任意值统一转为字符串，避免 JSON 序列化失败。"""
    if value is None:
        return None
    if hasattr(value, 'strftime'):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    return str(value)


def _format_news(orm_items: list) -> List[Dict[str, Any]]:
    """将 ORM 对象列表转换为 LLM 所需的最小字段集。必须在 session 打开期间调用。"""
    result = []
    for n in orm_items:
        pub = n.publish_time
        entry: Dict[str, Any] = {
            "title": n.title,
            "publish_time": pub.strftime('%Y-%m-%d %H:%M:%S') if pub else None,
        }
        content = n.content or ""
        entry["content"] = content[:_CONTENT_MAX] + "..." if len(content) > _CONTENT_MAX else content

        if n.sentiment_label is not None:
            entry["sentiment_label"] = n.sentiment_label
        if n.sentiment_score is not None:
            entry["sentiment_score"] = n.sentiment_score

        result.append(entry)
    return result


def _format_announcements(orm_items: list) -> List[Dict[str, Any]]:
    """公告专用格式化：突出 announcement_type / importance_level / url，不走情绪字段。"""
    result = []
    for n in orm_items:
        pub = n.publish_time
        result.append({
            "title": n.title,
            "publish_time": pub.strftime('%Y-%m-%d %H:%M:%S') if pub else None,
            "announcement_type": n.announcement_type,
            "importance_level": n.importance_level,
            "target_code": n.target_code,
            "target_name": n.target_name,
            "url": n.url,
        })
    return result


class SmartNewsTool(BaseTool):
    """
    新闻查询工具

    优先返回本地已采集数据（本地数据含情绪分析），若指定时间内本地无数据则实时从外部
    数据源采集后返回（实时数据无情绪分析）。
    """

    name = "news"
    description = "查询个股/板块/市场新闻。优先返回本地当日采集数据（含情绪分析），无数据时自动实时采集（无情绪数据）"

    tools = [
        (
            "stock_news",
            "查询个股新闻。优先返回本地已采集数据（含情绪分析），若指定时间内本地无数据则实时采集后返回（无情绪数据）",
            "get_stock_news",
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
                "hours": {"type": "integer", "description": "查询最近 N 小时内的新闻", "default": 24},
                "limit": {"type": "integer", "description": "返回数量上限", "default": 20},
            },
            {
                "symbol": "股票代码",
                "has_sentiment": "是否含情绪分析（本地数据为 true，实时采集数据为 false）",
                "count": "新闻数量",
                "news": "新闻列表，每条含 title/publish_time/content；本地数据还含 sentiment_label/sentiment_score",
            },
        ),
        (
            "sector_news",
            "查询板块新闻。优先返回本地已采集数据（含情绪分析），若指定时间内本地无数据则实时采集后返回（无情绪数据）",
            "get_sector_news",
            {
                "sector_name": {"type": "string", "description": "板块名称（如 '新能源'）"},
                "hours": {"type": "integer", "description": "查询最近 N 小时内的新闻", "default": 24},
                "limit": {"type": "integer", "description": "返回数量上限", "default": 20},
            },
            {
                "sector_name": "板块名称",
                "has_sentiment": "是否含情绪分析",
                "count": "新闻数量",
                "news": "新闻列表，每条含 title/publish_time/content；本地数据还含 sentiment_label/sentiment_score",
            },
        ),
        (
            "market_news",
            "查询市场级新闻（财经/宏观/期货等）。优先返回本地已采集数据，若指定时间内本地无数据则实时采集后返回",
            "get_market_news",
            {
                "hours": {"type": "integer", "description": "查询最近 N 小时内的新闻", "default": 24},
                "source": {"type": "string", "enum": ["caixin", "eastmoney_all", "baidu_economic", "cctv", "futures"], "description": "实时采集时使用的数据源", "default": "caixin"},
                "limit": {"type": "integer", "description": "返回数量上限", "default": 20},
            },
            {
                "has_sentiment": "是否含情绪分析",
                "count": "新闻数量",
                "news": "新闻列表，每条含 title/publish_time/content；本地数据还含 sentiment_label/sentiment_score",
            },
        ),
        (
            "stock_announcements",
            "查询个股交易所公告（业绩预告/异动/增减持/重组/回购/监管函等）。只查本地库，按规则重要性档位过滤（1=低/2=中/3=高）",
            "get_stock_announcements",
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
                "days": {"type": "integer", "description": "查询最近 N 天的公告", "default": 7},
                "min_importance_level": {"type": "integer", "description": "最低重要性档位（1=含全部 / 2=含中高 / 3=仅高）", "default": 2},
                "limit": {"type": "integer", "description": "返回数量上限", "default": 20},
            },
            {
                "symbol": "股票代码",
                "count": "公告数量",
                "announcements": "公告列表，每条含 title/publish_time/announcement_type/importance_level/target_name/url",
            },
        ),
    ]

    def __init__(self):
        cfg = get_config()
        self._db_path = cfg.database.path
        self._collector = NewsCollector(db_path=self._db_path)
        super().__init__()

    def _initialize(self):
        logger.debug("SmartNewsTool 初始化完成")

    # ------------------------------------------------------------------
    # 内部：本地查询
    # ------------------------------------------------------------------

    def _query_local(
        self,
        hours: int,
        limit: int,
        news_type: str | None = None,
        target_code: str | None = None,
    ) -> list:
        """查询本地数据库，返回 ORM 对象列表。"""
        db = get_database(self._db_path)
        cutoff = datetime.now() - timedelta(hours=hours)
        conditions = [
            or_(
                News.publish_time >= cutoff,
                and_(News.publish_time.is_(None), News.created_at >= cutoff),
            )
        ]
        if news_type:
            conditions.append(News.news_type == news_type)
        if target_code:
            conditions.append(News.target_code == target_code)

        with db.session_scope() as session:
            items = (
                session.query(News)
                .filter(and_(*conditions))
                .order_by(News.created_at.desc())
                .limit(limit)
                .all()
            )
            # session 关闭前完成序列化，避免 detached instance 错误
            return _format_news(items)

    # ------------------------------------------------------------------
    # 公开方法
    # ------------------------------------------------------------------

    def get_stock_news(self, symbol: str, hours: int = 24, limit: int = 20) -> Dict[str, Any]:
        hours = int(hours) if isinstance(hours, str) else hours
        limit = int(limit) if isinstance(limit, str) else limit

        local = self._query_local(hours=hours, limit=limit, target_code=symbol)
        if local:
            return {
                "symbol": symbol,
                "has_sentiment": True,
                "count": len(local),
                "news": local,
            }

        logger.debug(f"本地无 {symbol} 最近 {hours}h 新闻，fallback 到 API 采集")
        try:
            self._collector.collect_stock_news(stock_code=symbol)
            items = self._collector.get_stock_news(symbol, days=1, limit=limit)
        except Exception as e:
            logger.error(f"API 采集 {symbol} 新闻失败：{e}")
            return {"error": str(e), "symbol": symbol}

        news = [
            {
                "title": it.get("title"),
                "publish_time": _to_str(it.get("publish_time")),
                "content": (it.get("content") or "")[:_CONTENT_MAX] + ("..." if len(it.get("content") or "") > _CONTENT_MAX else ""),
            }
            for it in items
        ]
        return {"symbol": symbol, "has_sentiment": False, "count": len(news), "news": news}

    def get_sector_news(self, sector_name: str, hours: int = 24, limit: int = 20) -> Dict[str, Any]:
        hours = int(hours) if isinstance(hours, str) else hours
        limit = int(limit) if isinstance(limit, str) else limit

        local = self._query_local(hours=hours, limit=limit, news_type="sector", target_code=sector_name)
        if local:
            return {
                "sector_name": sector_name,
                "has_sentiment": True,
                "count": len(local),
                "news": local,
            }

        logger.debug(f"本地无 {sector_name} 最近 {hours}h 新闻，fallback 到 API 采集")
        try:
            self._collector.collect_sector_news(sector_name=sector_name)
            items = self._collector.get_sector_news(sector_name, days=1, limit=limit)
        except Exception as e:
            logger.error(f"API 采集 {sector_name} 新闻失败：{e}")
            return {"error": str(e), "sector_name": sector_name}

        news = [
            {
                "title": it.get("title"),
                "publish_time": _to_str(it.get("publish_time")),
                "content": (it.get("content") or "")[:_CONTENT_MAX] + ("..." if len(it.get("content") or "") > _CONTENT_MAX else ""),
            }
            for it in items
        ]
        return {"sector_name": sector_name, "has_sentiment": False, "count": len(news), "news": news}

    def get_market_news(self, hours: int = 24, source: str = "caixin", limit: int = 20) -> Dict[str, Any]:
        hours = int(hours) if isinstance(hours, str) else hours
        limit = int(limit) if isinstance(limit, str) else limit

        local = self._query_local(hours=hours, limit=limit, news_type="market")
        if local:
            return {"has_sentiment": True, "count": len(local), "news": local}

        logger.debug(f"本地无最近 {hours}h 市场新闻，fallback 到 API 采集（source={source}）")
        try:
            self._collector.collect_market_news(sources=[source])
            items = self._collector.get_market_news(days=1, limit=limit)
        except Exception as e:
            logger.error(f"API 采集市场新闻失败：{e}")
            return {"error": str(e)}

        news = [
            {
                "title": it.get("title"),
                "publish_time": _to_str(it.get("publish_time")),
                "content": (it.get("content") or "")[:_CONTENT_MAX] + ("..." if len(it.get("content") or "") > _CONTENT_MAX else ""),
            }
            for it in items
        ]
        return {"has_sentiment": False, "count": len(news), "news": news}

    def get_stock_announcements(
        self,
        symbol: str,
        days: int = 7,
        min_importance_level: int = 2,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        查询个股交易所公告（本地库）。

        数据源：ak.stock_notice_report 盘后采集，news_category='announcement'。
        重要性档位（规则打，非 LLM）：
          3 = 高（业绩预告/异动/增减持/重组/回购/监管函等直接影响股价）
          2 = 中（关联交易/担保/定期报告/高管变动等）
          1 = 低（流程性公告）
        """
        days = int(days) if isinstance(days, str) else days
        limit = int(limit) if isinstance(limit, str) else limit
        min_importance_level = int(min_importance_level) if isinstance(min_importance_level, str) else min_importance_level

        db = get_database(self._db_path)
        cutoff = datetime.now() - timedelta(days=days)
        with db.session_scope() as session:
            items = (
                session.query(News)
                .filter(
                    News.news_category == 'announcement',
                    News.target_code == symbol,
                    News.importance_level >= min_importance_level,
                    or_(
                        News.publish_time >= cutoff,
                        and_(News.publish_time.is_(None), News.created_at >= cutoff),
                    ),
                )
                .order_by(News.importance_level.desc(), News.publish_time.desc())
                .limit(limit)
                .all()
            )
            announcements = _format_announcements(items)

        return {
            "symbol": symbol,
            "count": len(announcements),
            "announcements": announcements,
        }
