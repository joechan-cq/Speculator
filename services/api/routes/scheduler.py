"""定时任务配置：读写 config.yaml 的 scheduler 段 + 热重启 Celery Beat。"""
from __future__ import annotations

import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import psutil
import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from config import reload_config
from src.monitor.logger import services_logger as logger

router = APIRouter(prefix="/scheduler", tags=["定时任务"])

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_YAML = _PROJECT_ROOT / "config" / "config.yaml"
BEAT_LOG = _PROJECT_ROOT / "logs" / "celery-beat.log"


class MarketDataUpdateConfig(BaseModel):
    enabled: bool
    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=59)


# ---------------------------------------------------------------------------
# 读写 config.yaml（只碰 scheduler 段，其他段原样保留）
# ---------------------------------------------------------------------------

def _load_yaml() -> dict:
    if not CONFIG_YAML.exists():
        return {}
    with open(CONFIG_YAML, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def _dump_yaml(data: dict) -> None:
    with open(CONFIG_YAML, 'w', encoding='utf-8') as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


# ---------------------------------------------------------------------------
# Beat 进程管理
# ---------------------------------------------------------------------------

def _find_beat_pids() -> list[int]:
    """按命令行查 Celery Beat 进程（跨平台）。"""
    pids = []
    for p in psutil.process_iter(['pid', 'cmdline']):
        try:
            cmdline = ' '.join(p.info.get('cmdline') or [])
            if 'celery' in cmdline and 'beat' in cmdline and 'worker' not in cmdline:
                pids.append(p.info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return pids


def _kill_beat() -> int:
    """杀死所有 Beat 进程，返回杀死数量。"""
    pids = _find_beat_pids()
    for pid in pids:
        try:
            p = psutil.Process(pid)
            p.terminate()
        except psutil.NoSuchProcess:
            pass
    # 等待退出，最多 3 秒
    gone, alive = psutil.wait_procs([psutil.Process(pid) for pid in pids if psutil.pid_exists(pid)],
                                     timeout=3)
    for p in alive:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    return len(pids)


def _start_beat() -> Optional[int]:
    """后台启动 Celery Beat（跨平台独立子进程），返回新 PID；失败返回 None。

    Windows: DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP + CREATE_BREAKAWAY_FROM_JOB
             让子进程彻底脱离 API 父进程，API 重启不影响 Beat
    Linux/macOS: start_new_session=True 新 session，脱离父进程组

    用 `sys.executable -m celery` 而不是 `celery`，避免 PATH 问题（Windows venv）。
    """
    BEAT_LOG.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(BEAT_LOG, 'a', encoding='utf-8', buffering=1)
    cmd = [sys.executable, '-m', 'celery', '-A', 'services.celery_config',
           'beat', '--loglevel=info']
    try:
        popen_kwargs = dict(
            stdout=log_f, stderr=subprocess.STDOUT,
            cwd=str(_PROJECT_ROOT),
            stdin=subprocess.DEVNULL,
            close_fds=True,
        )
        if platform.system() == 'Windows':
            # 需要同时设 DETACHED_PROCESS (0x08) + CREATE_NEW_PROCESS_GROUP (0x200)
            # 否则 Ctrl+C 父进程时会连带 kill 掉子进程
            DETACHED_PROCESS = 0x00000008
            CREATE_NEW_PROCESS_GROUP = 0x00000200
            popen_kwargs['creationflags'] = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs['start_new_session'] = True
        proc = subprocess.Popen(cmd, **popen_kwargs)
        # 父进程里关掉 log_f（子进程已拷贝 fd）
        try:
            log_f.close()
        except Exception:
            pass
        return proc.pid
    except Exception as e:
        logger.error(f"[scheduler] 启动 Beat 失败：{e}")
        try:
            log_f.close()
        except Exception:
            pass
        return None


def _restart_beat() -> dict:
    """杀旧 + 启新，返回操作结果。"""
    killed = _kill_beat()
    time.sleep(0.5)
    new_pid = _start_beat()
    return {"killed": killed, "new_pid": new_pid, "ok": new_pid is not None}


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------

@router.get("/data-fetch", summary="读取当前行情数据定时任务配置")
def get_data_fetch_config():
    data = _load_yaml()
    cfg = (data.get('scheduler') or {}).get('market_data_update') or {}
    return {
        "enabled": cfg.get('enabled', True),
        "hour": int(cfg.get('hour', 19)),
        "minute": int(cfg.get('minute', 0)),
        "day_of_week": "mon-fri",  # 固定
        "beat_pids": _find_beat_pids(),
    }


@router.put("/data-fetch", summary="修改行情数据定时任务配置 + 热重启 Beat")
def update_data_fetch_config(payload: MarketDataUpdateConfig):
    data = _load_yaml()
    data.setdefault('scheduler', {}).setdefault('market_data_update', {})
    data['scheduler']['market_data_update']['enabled'] = payload.enabled
    data['scheduler']['market_data_update']['hour'] = payload.hour
    data['scheduler']['market_data_update']['minute'] = payload.minute
    try:
        _dump_yaml(data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"写配置失败：{e}")

    reload_config()  # 刷新内存里的 global_config
    restart_result = _restart_beat()
    logger.info(
        f"[scheduler] 配置已更新 enabled={payload.enabled} "
        f"time={payload.hour:02d}:{payload.minute:02d}；Beat 重启={restart_result}"
    )
    return {
        "ok": True,
        "config": {
            "enabled": payload.enabled,
            "hour": payload.hour,
            "minute": payload.minute,
            "day_of_week": "mon-fri",
        },
        "restart": restart_result,
    }
