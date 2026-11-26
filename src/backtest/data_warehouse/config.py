"""数据仓路径与抓取参数配置。"""
from __future__ import annotations

from pathlib import Path

# 项目根目录（backtest_data 是根目录下的兄弟目录）
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
WAREHOUSE_ROOT = _PROJECT_ROOT / "backtest_data"

# 子目录（每个数据类一个）
DIR_META = WAREHOUSE_ROOT / "meta"
DIR_KLINE = WAREHOUSE_ROOT / "kline"
DIR_FUND_FLOW_INDIVIDUAL = WAREHOUSE_ROOT / "fund_flow_individual"
DIR_SECTOR_FUND_FLOW = WAREHOUSE_ROOT / "sector_fund_flow"
DIR_LHB = WAREHOUSE_ROOT / "lhb"
DIR_BLOCK_TRADE = WAREHOUSE_ROOT / "block_trade"
DIR_VALUATION = WAREHOUSE_ROOT / "valuation"
DIR_FINANCIAL = WAREHOUSE_ROOT / "financial"

# 每类接口的最小调用间隔（秒）。akshare 底层接口分家（eastmoney/sina/新浪/同花顺），
# 数值均为保守估计，实际未被封禁前不必再放大。
ENDPOINT_INTERVALS = {
    "eastmoney": 5.0,   # 东方财富接口（反爬严格，实测 1.5s 会被 IP 拉黑）
    "sina": 3.0,        # 新浪接口（kline 走这里）
    "tushare": 5.0,     # tushare pro（个股资金流走这里，避免频次触发限制）
    "lg": 2.0,          # 乐咕乐股（估值分位）
    "default": 2.0,
}

# tushare 数据目录（fund_flow 用，按日期分片）
DIR_FUND_FLOW_TUSHARE = WAREHOUSE_ROOT / "fund_flow_tushare"

# 合成板块资金流目录（由 fund_flow_tushare + 行业映射 aggregate 而来）
DIR_SECTOR_FUND_FLOW_SYN = WAREHOUSE_ROOT / "sector_fund_flow_syn"

# 龙虎榜目录（tushare top_list / top_inst 按日分片）
DIR_LHB_LIST = WAREHOUSE_ROOT / "lhb_list"
DIR_LHB_INST = WAREHOUSE_ROOT / "lhb_inst"

# 大宗交易目录（东财 stock_dzjy_mrmx，按日分片；抓取按 10 日窗口 chunk）
DIR_BLOCK_TRADE = WAREHOUSE_ROOT / "block_trade"
# 大宗需要往前多拉 30 天 buffer（7.1 "近一月大宗活跃"）
BLOCK_TRADE_FETCH_START = "20230501"
BLOCK_TRADE_FETCH_END = "20261125"
BLOCK_TRADE_CHUNK_DAYS = 10

# 回测结果目录（每日一个 parquet，支持中断续跑）
DIR_RESULTS_SCORES = WAREHOUSE_ROOT / "results" / "scores"

# 回测报表目录（聚合后的矩阵、消融、按市况分组等）
DIR_RESULTS_REPORT = WAREHOUSE_ROOT / "results" / "report"

# 估值目录（tushare daily_basic 按日分片；含 pe/pe_ttm/pb/ps/换手率/总市值/流通市值）
DIR_VALUATION = WAREHOUSE_ROOT / "valuation"
# PE 需要 3 年历史窗口（策略 7.1 估值分位判定）；20230415 = 信号起始日往前 3 年
VALUATION_FETCH_START = "20200806"
VALUATION_FETCH_END = "20261125"

# 单接口失败的重试与退避
MAX_RETRIES = 5
BACKOFF_BASE_SEC = 3.0  # 第 n 次重试等待 BACKOFF_BASE_SEC * 2**(n-1) 秒（3, 6, 12, 24s）

# 数据抓取窗口（比信号窗口两侧各留 buffer）
# - 前置 buffer 用于 MA20 / cum_pct_5d 等历史滑窗
# - 后置 buffer 用于 T+10 前瞻收益
# 原 stock_individual_fund_flow 有 120 日限制，改用 tushare moneyflow 后无此约束
# 2025-09 扩窗（往前 3 个月）起点：20250901
# 2026-11 再前推 3 个月：20240301
# 2026-11 再前推 6 个月：20230901
# 2026-11-13 再前推 3 个月：20230601
FETCH_START_DATE = "20230601"
FETCH_END_DATE = "20261125"

# 信号计算窗口（在 fetch 窗口内两端各留 20/10 日 buffer）
# 20251103 = 2026-02-02 往前 3 个月；20250901 后 MA20 已充满（> 40 交易日 buffer）
BACKTEST_START_DATE = "20230806"
BACKTEST_END_DATE = "20261111"
