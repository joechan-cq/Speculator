"""公告反向过滤：排除近期有重大事件的股票。

网格策略要的是"没事"的股票。无论利空（减持/立案/业绩预减）还是利好
（业绩预增/增持/重组）都会打穿网格 → 全部排除。

分 4 级：
  S 级（永久排除）：退市 / 立案调查 / 面值退市
  A 级（30 天排除）：减持 / 业绩预减 / 商誉减值 / 增持 / 回购预案
  B 级（7 天排除） ：问询函 / 诉讼 / 异常波动 / 重大合同 / 业绩预增
  C 级（3 天排除） ：其他重组 / 合作协议 / 处罚
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DB_PATH = _PROJECT_ROOT / 'data' / 'speculator.db'


# ============================================================
# 关键词分级
# ============================================================
S_LEVEL_KEYWORDS = (
    '退市风险', '面值退市', '终止上市', '*ST',
    '立案调查', '涉嫌违法',
)

A_LEVEL_KEYWORDS = (
    # 股东套现 & 爆仓风险
    '减持', '清仓式', '股东大额减持',
    # 业绩暴雷
    '业绩预减', '业绩预亏', '预亏', '首亏', '续亏',
    '业绩大幅下滑', '业绩变脸',
    # 财务减值
    '商誉减值', '资产减值', '大额计提',
    # 利好（也打穿网格）
    '业绩预增', '扭亏为盈', '预盈',
    '股东增持', '实际控制人增持', '要约收购',
    '回购预案', '资产重组', '重大重组',
)

B_LEVEL_KEYWORDS = (
    # 监管
    '问询函', '监管函', '处罚决定',
    # 法律纠纷（规模较大）
    '重大诉讼', '仲裁', '被执行人',
    # 异常
    '股票交易异常波动',
    # 股权
    '股权激励', '员工持股计划',
    '收购兼并', '重大合同', '中标',
    # 分红（短期波动）
    '分红方案', '利润分配',
)

C_LEVEL_KEYWORDS = (
    # 回购实施（渐进消化）
    '回购实施', '回购进展',
    # 一般合作
    '签订协议', '战略合作',
    # 质押变动（不一定爆仓但有波动风险）
    '股份质押', '质押率',
    # 其他小规模变动
    '对外投资', '投资设立',
)

# 排除天数
_EXCLUDE_DAYS = {
    'S': None,   # 永久
    'A': 30,
    'B': 7,
    'C': 3,
}


# ============================================================
# 构建风险映射
# ============================================================
def _classify_level(text: str) -> str | None:
    """返回最严重的命中级别，没有返回 None"""
    for kw in S_LEVEL_KEYWORDS:
        if kw in text:
            return 'S'
    for kw in A_LEVEL_KEYWORDS:
        if kw in text:
            return 'A'
    for kw in B_LEVEL_KEYWORDS:
        if kw in text:
            return 'B'
    for kw in C_LEVEL_KEYWORDS:
        if kw in text:
            return 'C'
    return None


def build_risk_map(db_path: str | Path | None = None) -> dict[str, set[str]]:
    """
    扫描近 30 天公告（涵盖 A 级最大窗口），
    返回 symbol → set[risk_level]（保留所有命中级别）。

    用一次 SQL 全量拉取 → O(N) 关键词匹配，不是 per-symbol 查询（性能友好）。
    """
    path = Path(db_path) if db_path else _DB_PATH
    if not path.exists():
        return {}

    # 最早要看 30 天前（A 级窗口）
    cutoff = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    conn = sqlite3.connect(str(path))
    try:
        rows = conn.execute("""
            SELECT target_code, title, announcement_type, publish_time
            FROM news
            WHERE news_category='announcement'
              AND publish_time >= ?
        """, (cutoff,)).fetchall()
    finally:
        conn.close()

    # 按 symbol 归纳每个级别的最晚一次公告时间
    # risk_map[sym] = {level: 最晚命中的 publish_date}
    now = datetime.now()
    risk_map: dict[str, dict[str, datetime]] = defaultdict(dict)
    for sym, title, atype, pub_str in rows:
        text = f"{title or ''} {atype or ''}"
        level = _classify_level(text)
        if level is None:
            continue
        try:
            pub = datetime.fromisoformat(pub_str) if pub_str else now
        except Exception:
            pub = now
        # 保留最新的
        if level not in risk_map[sym] or pub > risk_map[sym][level]:
            risk_map[sym][level] = pub

    # 转成 symbol → set[有效排除级别]
    out: dict[str, set[str]] = {}
    for sym, level_dates in risk_map.items():
        active_levels: set[str] = set()
        for level, pub in level_dates.items():
            excl_days = _EXCLUDE_DAYS[level]
            if excl_days is None:
                active_levels.add(level)        # S 级永久
            else:
                days_ago = (now - pub).days
                if days_ago <= excl_days:
                    active_levels.add(level)
        if active_levels:
            out[sym] = active_levels
    return out


def is_blocked(risk_map: dict[str, set[str]], symbol: str) -> bool:
    """symbol 是否当前被公告反向过滤拦截"""
    return symbol in risk_map and len(risk_map[symbol]) > 0
