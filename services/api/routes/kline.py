"""K 线数据 API 路由

- POST /api/kline/update       触发全市场 kline 更新（异步，立即返回）
- GET  /api/kline/progress     查询当前进度（JSON，含 state/percent/counts/eta）
- GET  /api/kline/stocks       列出已抓取的股票（可按代码或名称模糊搜）
- GET  /api/kline/{symbol}     获取单只股票最近 N 天的日线数据
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from src.monitor.logger import services_logger as logger

router = APIRouter(prefix="/kline", tags=["K 线数据"])

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = _PROJECT_ROOT / "data" / "market_data" / "kline"
PROGRESS_FILE = DATA_DIR / "_progress.json"
LOCK_FILE = DATA_DIR / "_update.lock"
STOCK_LIST_FILE = _PROJECT_ROOT / "data" / "market_data" / "stock_list.parquet"  # 由 kline_updater 维护


@router.post("/update", summary="触发统一行情数据更新（kline + valuation + block_trade）")
def trigger_update():
    """触发统一行情数据串行更新（kline → valuation → block_trade）。

    走 Celery 异步队列（与 Beat 定时任务共用），每步内有独立文件锁跨进程防并发。
    """
    if LOCK_FILE.exists():
        return {"started": False, "message": "已有 kline 子任务在运行（文件锁），请查进度"}
    try:
        from src.market_data.market_data_updater_task import update_all_market_data_task
        async_result = update_all_market_data_task.delay()
        logger.info(f"[md] 已提交统一行情更新任务 id={async_result.id}")
        return {
            "started": True,
            "task_id": async_result.id,
            "message": "统一行情数据更新已提交 Celery 队列（kline → valuation → block_trade），可查 /progress",
        }
    except Exception as e:
        logger.error(f"[md] 提交 Celery 失败: {e}")
        raise HTTPException(status_code=500, detail=f"Celery 不可用: {e}")


@router.get("/progress", summary="查询统一更新进度（含各子步骤）")
def get_progress():
    """
    返回统一编排进度（`_combined_progress.json`）+ 各子步骤进度（kline / valuation / block_trade）。

    前端用 `combined` 字段展示整体状态，用 `sub` 字段展示当前运行步骤的详细进度（百分比、ETA）。
    """
    md_dir = _PROJECT_ROOT / "data" / "market_data"
    combined_path = md_dir / "_combined_progress.json"
    sub_paths = {
        "kline": md_dir / "kline" / "_progress.json",
        "valuation": md_dir / "valuation" / "_progress.json",
        "block_trade": md_dir / "block_trade" / "_progress.json",
    }

    def _safe_read(p: Path) -> dict:
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except Exception:
            return {}

    combined = _safe_read(combined_path)
    sub = {name: _safe_read(p) for name, p in sub_paths.items()}

    if not combined and not any(sub.values()):
        return {"state": "idle", "message": "尚无更新记录"}

    return {
        "combined": combined or {"state": "unknown"},
        "sub": sub,
    }


@router.get("/stocks", summary="已抓取股票列表（可搜索）")
def list_stocks(
    q: str = Query("", description="按代码或名称模糊搜（空字符串返回全部）"),
    limit: int = Query(500, description="返回最大数量"),
):
    if not DATA_DIR.exists():
        return {"count": 0, "stocks": []}
    files = sorted(DATA_DIR.glob("[0-9]*.parquet"))
    name_map: dict[str, str] = {}
    if STOCK_LIST_FILE.exists():
        try:
            sl = pd.read_parquet(STOCK_LIST_FILE)
            name_map = dict(zip(sl["symbol"].astype(str), sl["name"]))
        except Exception:
            pass
    q_lower = q.lower()
    stocks = []
    for p in files:
        sym = p.stem
        name = name_map.get(sym, "")
        if q_lower and q_lower not in sym.lower() and q_lower not in name.lower():
            continue
        stocks.append({"symbol": sym, "name": name})
        if len(stocks) >= limit:
            break
    return {"count": len(stocks), "stocks": stocks, "truncated": len(stocks) >= limit}


@router.get("/{symbol}", summary="获取单只股票 K 线")
def get_kline(
    symbol: str,
    days: int = Query(30, description="返回最近 N 个交易日"),
):
    p = DATA_DIR / f"{symbol}.parquet"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"本地无 {symbol} 数据，请先触发更新")
    try:
        df = pd.read_parquet(p).sort_values("trade_date").tail(days).reset_index(drop=True)
        # NaN/Inf 替换为 None，兼容 JSON
        df = df.where(df.notna(), None)
        import math
        records = df.to_dict(orient="records")
        for row in records:
            for k, v in list(row.items()):
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    row[k] = None
        return {"symbol": symbol, "count": len(df), "data": records}
    except Exception as e:
        logger.error(f"[kline] 读 {symbol} 失败: {e}")
        raise HTTPException(status_code=500, detail=f"读取失败: {e}")


@router.get("/{symbol}/valuation", summary="获取单只股票估值（本地缓存）")
def get_valuation(symbol: str):
    """返回该股最新估值 + PE 分位（基于本地 valuation 索引）。本地无数据返回 404。"""
    import math
    val_dir = _PROJECT_ROOT / "data" / "market_data" / "valuation"
    if not val_dir.exists():
        raise HTTPException(status_code=404, detail="本地无估值数据，请先跑 valuation_updater")
    # 用现有服务（已内置本地优先 + fallback）
    from src.market_data.valuation_data import ValuationDataService, _load_local_valuation_index
    svc = ValuationDataService()
    idx = _load_local_valuation_index()
    if symbol not in idx:
        raise HTTPException(status_code=404, detail=f"本地无 {symbol} 估值记录")
    df = idx[symbol]
    latest_row = df.iloc[-1].to_dict()
    # 清理 NaN
    for k, v in list(latest_row.items()):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            latest_row[k] = None
    # PE 分位
    pct = svc.calculate_pe_percentile(symbol, months=36)
    # 股息率
    div = svc.get_dividend_yield(symbol) if "dv_ratio" in df.columns else {}
    return {
        "symbol": symbol,
        "latest": latest_row,
        "pe_percentile_36m": pct,
        "dividend_yield": div,
        "history_count": len(df),
    }


@router.get("/{symbol}/block_trade", summary="获取单只股票大宗交易活跃度（本地缓存）")
def get_block_trade(symbol: str):
    """返回该股在"近一月大宗活跃榜"中的记录（本地缓存）；不在榜返回 null 字段。"""
    import math
    local_file = _PROJECT_ROOT / "data" / "market_data" / "block_trade" / "active_latest.parquet"
    if not local_file.exists():
        raise HTTPException(status_code=404, detail="本地无大宗数据，请先跑 block_trade_updater")
    try:
        df = pd.read_parquet(local_file)
        if "_empty" in df.columns:
            return {"symbol": symbol, "on_board": False, "data": None}
        row = df[df["symbol"] == symbol]
        if row.empty:
            return {"symbol": symbol, "on_board": False, "data": None}
        r = row.iloc[0].to_dict()
        for k, v in list(r.items()):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                r[k] = None
        return {"symbol": symbol, "on_board": True, "data": r}
    except Exception as e:
        logger.error(f"[block_trade] 读 {symbol} 失败: {e}")
        raise HTTPException(status_code=500, detail=f"读取失败: {e}")
