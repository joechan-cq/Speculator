"""
新闻数据模型
"""
from datetime import datetime, date
from typing import List, Optional, Dict, Any
import hashlib
import json


# 公告重要性关键词（子串匹配，用于规则打分）
# HIGH (importance_level=3)：直接影响股价的事件
_HIGH_KEYWORDS = [
    '异常波动',
    '业绩预告', '业绩预增', '业绩预减', '业绩快报', '扭亏', '首亏', '续亏',
    '增持', '减持', '质押', '冻结', '权益变动',
    '股权转让', '要约收购',
    '资产重组', '重大资产', '收购', '出售资产', '股权激励',
    '回购',
    '重大合同', '中标', '签订协议',
    '监管问询', '监管函', '问询函', '处罚', '立案调查',
    '退市', '停牌', '异动', '风险提示',
    '控制人变更', '实际控制人',
    '分配预案', '增发预案', '定向增发', '定增',
    '补贴', '资助',
    '诉讼仲裁',
    '限售股份上市流通',
    '月度经营',
]
# MID (importance_level=2)：次要但相关的公告
_MID_KEYWORDS = [
    '关联交易', '对外担保', '提供担保', '担保公告',
    '对外投资', '投资设立', '增资扩股',
    '董事', '监事', '高管', '辞职', '聘任',
    '调研活动',
    '季报', '半年报', '年报', '定期报告',
    '分配方案', '利润分配',
    '一致行动人', '员工持股',
    '注册资本变更', '募集资金',
]


class NewsItem:
    """新闻数据项"""

    def __init__(
        self,
        title: str,
        content: str,
        source: str,
        url: str,
        publish_time: datetime,
        news_type: str = 'stock',
        target_code: str = '',
        target_name: str = '',
        keywords: Optional[List[str]] = None,
        summary: str = '',
        tags: Optional[List[str]] = None,
        sentiment_score: float = 0.0,
        sentiment_label: str = '',
        importance_score: float = 0.0,
        raw_data: Optional[Dict[str, Any]] = None,
        checksum: str = '',
        announcement_type: str = '',
        importance_level: int = 1,
        news_category: str = 'regular',
    ):
        """
        初始化新闻项
        
        Args:
            title: 新闻标题
            content: 新闻内容
            source: 新闻来源
            url: 新闻链接
            publish_time: 发布时间
            news_type: 新闻类型 (stock/sector/market)
            target_code: 目标代码（股票代码/板块代码）
            target_name: 目标名称（股票名称/板块名称）
            keywords: 关键词列表
            summary: 新闻摘要
            tags: 标签列表
            sentiment_score: 情绪得分
            sentiment_label: 情绪标签
            importance_score: 重要性得分
            raw_data: 原始数据
            checksum: 数据校验和
        """
        self.title = title
        self.content = content
        self.source = source
        self.url = url
        self.publish_time = publish_time
        self.news_type = news_type
        self.target_code = target_code
        self.target_name = target_name
        self.keywords = keywords or []
        self.summary = summary
        self.tags = tags or []
        self.sentiment_score = sentiment_score
        self.sentiment_label = sentiment_label
        self.importance_score = importance_score
        self.announcement_type = announcement_type
        self.importance_level = importance_level
        self.news_category = news_category
        self.raw_data = raw_data or {}
        # 用 url（唯一性强）或 title+publish_time 计算去重指纹
        if not checksum:
            key = self.url.strip() if self.url and self.url.strip() else (
                f"{self.title}|{self.publish_time.strftime('%Y%m%d%H%M%S') if self.publish_time else ''}"
            )
            checksum = hashlib.md5(key.encode('utf-8')).hexdigest()
        self.checksum = checksum
    
    @classmethod
    def from_akshare(cls, row: Dict[str, Any], news_type: str, 
                     target_code: str, target_name: str, source: str = 'eastmoney') -> 'NewsItem':
        """
        从 AKShare 数据创建 NewsItem
        
        Args:
            row: AKShare 返回的行数据
            news_type: 新闻类型
            target_code: 目标代码
            target_name: 目标名称
            source: 数据源
            
        Returns:
            NewsItem: 新闻项
        """
        keywords = []
        keyword_str = row.get('keyword', '') or row.get('关键词', '')
        if keyword_str:
            keywords = [k.strip() for k in keyword_str.split(';') if k.strip()]
        
        publish_time = row.get('date') or row.get('发布时间')
        if isinstance(publish_time, str):
            try:
                publish_time = datetime.strptime(publish_time, '%Y-%m-%d %H:%M:%S')
            except:
                publish_time = datetime.now()
        elif not isinstance(publish_time, datetime):
            publish_time = datetime.now()
        
        return cls(
            title=row.get('title', '') or row.get('新闻标题', ''),
            content=row.get('content', '') or row.get('新闻内容', ''),
            source=row.get('source', '') or row.get('文章来源', source),
            url=row.get('url', '') or row.get('新闻链接', ''),
            publish_time=publish_time,
            news_type=news_type,
            target_code=target_code,
            target_name=target_name,
            keywords=keywords
        )
    
    @staticmethod
    def rule_importance(announcement_type: str, title: str = '') -> int:
        """
        基于公告类型 + 标题的子串关键词，规则打重要性档位。
        用于交易所公告（news_category='announcement'），不走 LLM。

        Returns:
            3 (高): 直接影响股价（业绩预告/异动/增减持/重组/回购/监管等）
            2 (中): 次要相关（关联交易/担保/定期报告/高管变动等）
            1 (低): 流程性/噪音公告
        """
        text = f"{announcement_type or ''} {title or ''}"
        if any(k in text for k in _HIGH_KEYWORDS):
            return 3
        if any(k in text for k in _MID_KEYWORDS):
            return 2
        return 1

    @classmethod
    def from_announcement_em(cls, row: Dict[str, Any]) -> 'NewsItem':
        """
        从东财 ak.stock_notice_report 返回的 DataFrame 行创建公告 NewsItem。

        东财字段：代码 / 名称 / 公告标题 / 公告类型 / 公告日期 / 网址

        content 用 '标题 · 公告类型' 兜底，保证非空（下游 sentiment prompt 和 agent 查询都依赖 content 非空）。
        checksum 走基类逻辑（md5(url)），url 作为公告唯一键足够。
        """
        code = str(row.get('代码', '')).strip()
        name = str(row.get('名称', '')).strip()
        title = str(row.get('公告标题', '')).strip()
        atype = str(row.get('公告类型', '')).strip()
        url = str(row.get('网址', '')).strip()

        pub = row.get('公告日期')
        # akshare 的"公告日期"可能是 str / pandas.Timestamp / datetime.date / datetime.datetime
        # date 不是 datetime 的子类，isinstance(x, datetime) 对 date 返回 False，必须单独处理
        if isinstance(pub, str):
            try:
                publish_time = datetime.fromisoformat(pub)
            except Exception:
                try:
                    publish_time = datetime.strptime(pub, '%Y-%m-%d')
                except Exception:
                    publish_time = datetime.now()
        elif isinstance(pub, datetime):
            publish_time = pub
        elif isinstance(pub, date):
            publish_time = datetime(pub.year, pub.month, pub.day)
        elif hasattr(pub, 'to_pydatetime'):  # pandas.Timestamp
            try:
                publish_time = pub.to_pydatetime()
            except Exception:
                publish_time = datetime.now()
        else:
            publish_time = datetime.now()

        return cls(
            title=title,
            content=f"{title} · {atype}" if atype else title,
            source='eastmoney_notice',
            url=url,
            publish_time=publish_time,
            news_type='stock',
            target_code=code,
            target_name=name,
            announcement_type=atype,
            importance_level=cls.rule_importance(atype, title),
            news_category='announcement',
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'title': self.title,
            'content': self.content,
            'source': self.source,
            'url': self.url,
            'publish_time': self.publish_time.strftime('%Y-%m-%d %H:%M:%S') if self.publish_time else None,
            'news_type': self.news_type,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'keywords': json.dumps(self.keywords, ensure_ascii=False) if self.keywords else '[]',
            'announcement_type': self.announcement_type,
            'importance_level': self.importance_level,
            'news_category': self.news_category,
        }
    
    def __repr__(self) -> str:
        return f"<NewsItem(title='{self.title}', type='{self.news_type}', target='{self.target_name}')>"
