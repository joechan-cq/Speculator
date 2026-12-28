"""数据仓命令行入口。

用法：
    python -m src.backtest.data_warehouse.cli stock_list
    python -m src.backtest.data_warehouse.cli trade_cal
    python -m src.backtest.data_warehouse.cli all       # 依次跑所有 Phase 1 fetcher
"""
from __future__ import annotations

import sys

from src.monitor.logger import agent_logger as logger

from .fetchers import (
    block_trade,
    fund_flow_individual,
    fund_flow_tushare,
    futures_night,
    kline,
    lhb,
    sector_fund_flow_syn,
    stock_industry,
    stock_list,
    trade_cal,
    valuation,
)

_PHASE1 = {
    "stock_list": stock_list.fetch_and_save,
    "trade_cal": trade_cal.fetch_and_save,
}

_PHASE2 = {
    "kline": kline.fetch_and_save,
    "fund_flow_tushare": fund_flow_tushare.fetch_and_save,
    # fund_flow_individual: 东财源被封，暂不用，保留代码以备恢复
}

_PHASE3 = {
    "stock_industry": stock_industry.fetch_and_save,
    "sector_fund_flow_syn": sector_fund_flow_syn.fetch_and_save,
    "lhb": lhb.fetch_and_save,
    "block_trade": block_trade.fetch_and_save,
    "valuation": valuation.fetch_and_save,
    "futures_night": futures_night.fetch_and_save,
    # 其他 Phase 3 fetcher（财务）稍后加入
}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1

    all_targets = {**_PHASE1, **_PHASE2, **_PHASE3}
    target = argv[1]

    if target == "phase1":
        for name, func in _PHASE1.items():
            logger.info(f"=== 开始 {name} ===")
            func()
        return 0
    if target == "phase2":
        for name, func in _PHASE2.items():
            logger.info(f"=== 开始 {name} ===")
            func()
        return 0
    if target == "phase3":
        for name, func in _PHASE3.items():
            logger.info(f"=== 开始 {name} ===")
            func()
        return 0

    func = all_targets.get(target)
    if not func:
        print(f"未知目标：{target}")
        print(__doc__)
        return 1

    func()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
