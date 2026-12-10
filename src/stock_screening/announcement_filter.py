"""公告反向过滤：排除近期有重大事件的股票。

网格策略要的是"没事"的股票。无论利空（减持/立案/业绩预减）还是利好
（业绩预增/增持/重组）都会打穿网格 → 全部排除。

分 4 级：
  S 级（永久排除）：退市 / 立案调查 / 面值退市
  A 级（60 天）：减持 / 业绩预减 / 商誉减值 / 增持 / 回购预案 / 重组 / 高送转 / 定增
  B 级（30 天）：问询函 / 诉讼 / 异常波动 / 重大合同 / 业绩预增 / 可转债发行 / 协议转让
  C 级（7 天） ：回购实施 / 股份质押 / 一般合作

否定词：标题含 "取消/终止/未实施/届满/撤回" 的事件 → 视为已释放，放行。
"""
from __future__ import annotations

import logging
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DB_PATH = _PROJECT_ROOT / 'data' / 'speculator.db'

logger = logging.getLogger(__name__)


# ============================================================
# 关键词分级
# ============================================================
S_LEVEL_KEYWORDS = (
    '退市风险', '面值退市', '终止上市', '*ST',
    '立案调查', '涉嫌违法',
)

A_LEVEL_KEYWORDS = (
    # 股东套现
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
    # 新增 P1：重大资产购买、高送转、定增
    '重大资产购买', '购买资产',
    '高送转', '资本公积转增',
    '定向增发', '非公开发行', '向特定对象发行',
)

B_LEVEL_KEYWORDS = (
    # 监管
    '问询函', '监管函', '处罚决定',
    # 法律纠纷
    '重大诉讼', '仲裁', '被执行人',
    # 异常
    '股票交易异常波动',
    # 股东行为
    '收购兼并', '重大合同', '中标',
    '协议转让',
    # 可转债
    '可转债发行', '转股价格下修', '向下修正',
)

C_LEVEL_KEYWORDS = (
    # 回购实施（渐进消化）
    '回购实施', '回购进展',
    # 一般合作
    '签订协议', '战略合作',
    # 质押
    '股份质押', '质押率',
    # 其他小规模变动
    '对外投资', '投资设立',
)

# 否定词：标题含以下任一 → 视为"已取消/已释放"，放行
NEGATION_WORDS = (
    '取消', '撤回', '终止',
    '未实施', '届满未实施', '届满',
    '未达成', '未成行', '不再实施',
    '股东增持计划实施完成',  # 完成的事件
)

# 排除天数（分级调整：P1 修复）
_EXCLUDE_DAYS = {
    'S': None,   # 永久
    'A': 60,     # 从 30 升到 60（减持链 / 重组周期常>30 天）
    'B': 30,     # 从 7 升到 30（问询函等财务异常 7 天太短）
    'C': 7,      # 从 3 升到 7
}


# ============================================================
# 分类逻辑
# ============================================================
def _classify_level(text: str) -> str | None:
    """返回最严重的命中级别，没有返回 None。
    先检查否定词——如果事件已取消/终止，放行。
    """
    # 否定词优先：事件已释放的放行
    if any(neg in text for neg in NEGATION_WORDS):
        return None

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


# ============================================================
# 构建风险映射
# ============================================================
# S 级需要全历史查（P0 修复：避免 SQL 30 天 cutoff 把永久窗口砍掉）
_S_LEVEL_LOOKBACK_DAYS = 365 * 3
# A/B/C 级最长窗口 60 天（A 级）
_AB_LEVEL_LOOKBACK_DAYS = max(_EXCLUDE_DAYS['A'] or 0,
                              _EXCLUDE_DAYS['B'] or 0,
                              _EXCLUDE_DAYS['C'] or 0)


def build_risk_map(db_path: str | Path | None = None) -> dict[str, set[str]]:
    """
    扫描公告 → 返回 symbol → set[有效排除级别]

    分两次 SQL（P0 修复）：
    - S 级：全历史（至少 3 年）
    - A/B/C 级：近 60 天（A 级最大窗口）
    """
    path = Path(db_path) if db_path else _DB_PATH
    if not path.exists():
        logger.warning(f"[grid/announcement] DB 不存在: {path}，公告过滤跳过")
        return {}

    now = datetime.now()
    cutoff_s = (now - timedelta(days=_S_LEVEL_LOOKBACK_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    cutoff_abc = (now - timedelta(days=_AB_LEVEL_LOOKBACK_DAYS)).strftime('%Y-%m-%d %H:%M:%S')

    try:
        conn = sqlite3.connect(str(path))
        # 全市场扫（一次查两段：S 级全历史 + ABC 近 60 天）
        rows_all = conn.execute("""
            SELECT target_code, title, announcement_type, publish_time
            FROM news
            WHERE news_category='announcement'
              AND publish_time >= ?
        """, (cutoff_s,)).fetchall()
        conn.close()
    except Exception as e:
        logger.warning(f"[grid/announcement] 公告查询失败: {e}", exc_info=True)
        return {}

    # 分级归纳：每 (sym, level) 保留最新时间
    level_latest: dict[tuple[str, str], datetime] = {}
    total_hits = 0
    skipped_by_neg = 0
    for sym, title, atype, pub_str in rows_all:
        if not sym:
            continue
        text = f"{title or ''} {atype or ''}"
        # 统计否定词命中
        if any(neg in text for neg in NEGATION_WORDS):
            level = None
            skipped_by_neg += 1
        else:
            level = _classify_level(text)
        if level is None:
            continue
        try:
            pub = datetime.fromisoformat(pub_str) if pub_str else None
        except Exception:
            # 解析失败：跳过这条（避免静默永久拉黑）
            logger.warning(f"[grid/announcement] publish_time 解析失败 sym={sym} raw={pub_str!r}")
            continue
        if pub is None:
            continue
        total_hits += 1

        # A/B/C 级的"近 60 天"硬裁掉更早的记录（减少冗余，S 级不裁）
        if level != 'S':
            if (now - pub).days > _AB_LEVEL_LOOKBACK_DAYS:
                continue

        key = (sym, level)
        if key not in level_latest or pub > level_latest[key]:
            level_latest[key] = pub

    # 应用排除天数判定
    out: dict[str, set[str]] = defaultdict(set)
    for (sym, level), pub in level_latest.items():
        excl_days = _EXCLUDE_DAYS[level]
        if excl_days is None:
            # S 级永久
            out[sym].add(level)
        else:
            days_ago = (now - pub).days
            if days_ago <= excl_days:
                out[sym].add(level)

    # 统计日志（P1：build_risk_map 日志埋点）
    from collections import Counter
    level_counter: Counter = Counter()
    for levels in out.values():
        for lv in levels:
            level_counter[lv] += 1
    logger.info(
        f"[grid/announcement] build_risk_map: 总公告 {len(rows_all)}，"
        f"否定词跳过 {skipped_by_neg}，命中 {total_hits}，"
        f"有效拉黑 {len(out)} 只（S={level_counter['S']} "
        f"A={level_counter['A']} B={level_counter['B']} C={level_counter['C']}）"
    )

    return dict(out)


def is_blocked(risk_map: dict[str, set[str]], symbol: str) -> bool:
    """symbol 是否当前被公告反向过滤拦截"""
    return symbol in risk_map and len(risk_map[symbol]) > 0
