"""统一行情数据更新编排器（prod）。

串行跑三个 updater：**kline → valuation → block_trade**。

- 串行保证不同数据源（sina / tushare / 东财）不叠加触发反爬
- 每个 updater 内部仍有自己的文件锁（跨进程防并发）
- 单一进度文件 `data/market_data/_combined_progress.json`
- 任一步骤失败不中断，继续下一个（独立 try/except）

供 Celery Beat 每日盘后统一触发。单独 updater 仍可手动跑或 API 触发。
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from src.market_data.block_trade_updater import update_block_trade_active
from src.market_data.kline_updater import update_all_kline, UpdateInProgressError as KlineLocked
from src.market_data.valuation_updater import update_all_valuation, UpdateInProgressError as ValLocked
from src.market_data.block_trade_updater import UpdateInProgressError as BlkLocked
from src.monitor.logger import agent_logger as logger

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
COMBINED_PROGRESS_FILE = _PROJECT_ROOT / "data" / "market_data" / "_combined_progress.json"

# 子任务配置：串行顺序 + 各自参数
_PIPELINE = [
    # (step_name, callable, kwargs, lock_error_class)
    ("kline", update_all_kline, {"max_lookback_days": 30}, KlineLocked),
    ("valuation", update_all_valuation, {"max_lookback_days": 750}, ValLocked),
    ("block_trade", update_block_trade_active, {}, BlkLocked),
]


def _write_combined_progress(payload: Dict[str, Any]) -> None:
    COMBINED_PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    COMBINED_PROGRESS_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


def update_all_market_data() -> Dict[str, Any]:
    """串行跑 kline → valuation → block_trade。返回每步结果汇总。"""
    overall_start = time.time()
    results: Dict[str, Any] = {}
    status_summary: Dict[str, str] = {}

    _write_combined_progress({
        "state": "running",
        "current_step": _PIPELINE[0][0],
        "completed_steps": [],
        "started_at": datetime.now().isoformat(timespec="seconds"),
    })

    for step_name, fn, kwargs, locked_err in _PIPELINE:
        step_start = time.time()
        logger.info(f"[md_upd] === 开始步骤: {step_name} ===")
        _write_combined_progress({
            "state": "running",
            "current_step": step_name,
            "completed_steps": list(status_summary.keys()),
            "step_statuses": status_summary,
            "elapsed_sec": round(time.time() - overall_start, 1),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        })
        try:
            result = fn(**kwargs)
            results[step_name] = result
            status_summary[step_name] = "ok"
            logger.info(f"[md_upd] {step_name} 完成，耗时 {time.time()-step_start:.1f}s")
        except locked_err as e:
            status_summary[step_name] = "locked"
            results[step_name] = {"error": "locked", "message": str(e)}
            logger.warning(f"[md_upd] {step_name} 已有锁，跳过: {e}")
        except Exception as e:
            status_summary[step_name] = "failed"
            results[step_name] = {"error": type(e).__name__, "message": str(e)}
            logger.error(f"[md_upd] {step_name} 失败: {type(e).__name__}: {e}")
            # 不中断，继续下一个

    overall_elapsed = time.time() - overall_start
    final = {
        "state": "done",
        "step_statuses": status_summary,
        "results": results,
        "elapsed_sec": round(overall_elapsed, 1),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
    }
    _write_combined_progress(final)
    logger.info(f"[md_upd] 全部完成: {status_summary}，总耗时 {overall_elapsed:.1f}s")
    return final


if __name__ == "__main__":
    update_all_market_data()
