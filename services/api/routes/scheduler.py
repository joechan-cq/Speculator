"""定时任务配置：读写 config.yaml 的 scheduler 段 + 热重启 Celery Beat。"""
from __future__ import annotations

import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import psutil
from ruamel.yaml import YAML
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
# 读写 config.yaml（只碰 scheduler 段，其他段 + 所有注释原样保留）
# 用 ruamel.yaml（RoundTrip 模式），避免 PyYAML 的注释抹除问题
# ---------------------------------------------------------------------------

_yaml_rt = YAML()
_yaml_rt.preserve_quotes = True
# 不调 .indent()：让 ruamel 保留原文件的缩进风格（RoundTrip 模式默认行为）


def _load_yaml() -> dict:
    if not CONFIG_YAML.exists():
        return {}
    with open(CONFIG_YAML, 'r', encoding='utf-8') as f:
        data = _yaml_rt.load(f)
    return data if data is not None else {}


def _dump_yaml(data: dict) -> None:
    with open(CONFIG_YAML, 'w', encoding='utf-8') as f:
        _yaml_rt.dump(data, f)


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
    """杀死所有 Beat 进程，返回**实际杀死**数量。"""
    pids = _find_beat_pids()
    # 收集 Process 对象 + 发 terminate；中途 pid 已退出则忽略
    procs: list[psutil.Process] = []
    for pid in pids:
        try:
            p = psutil.Process(pid)
            p.terminate()
            procs.append(p)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    # 等待退出，最多 3 秒
    gone, alive = psutil.wait_procs(procs, timeout=3)
    # 对仍存活的强制 kill
    for p in alive:
        try:
            p.kill()
            p.wait(timeout=1)
            gone.append(p)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired):
            pass
    return len(gone)


def _start_beat() -> Optional[int]:
    """后台启动 Celery Beat（跨平台独立子进程），返回新 PID；失败返回 None。

    Windows: DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP + CREATE_BREAKAWAY_FROM_JOB
             让子进程彻底脱离 API 父进程，API 重启不影响 Beat
    Linux/macOS: start_new_session=True 新 session，脱离父进程组

    用 `sys.executable -m celery` 而不是 `celery`，避免 PATH 问题（Windows venv）。
    """
    BEAT_LOG.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(BEAT_LOG, 'a', encoding='utf-8', buffering=1)
    # -S celery.beat.Scheduler 用内存调度器，不建 celerybeat-schedule 持久化文件
    # 彻底杜绝「旧 crontab 幸存」污染（Beat 停机漏跑的任务不补跑，日度任务可接受）
    cmd = [sys.executable, '-m', 'celery', '-A', 'services.celery_config',
           'beat', '--loglevel=info', '-S', 'celery.beat.Scheduler']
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


def _clean_beat_state() -> int:
    """删 celerybeat-schedule 状态文件，避免 PersistentScheduler 加载旧 crontab。

    Beat 启动时会合并持久化 entries 和 config 新 entries，旧 entry 可能"幸存"，
    导致同一任务名在多个旧时间点同时触发。删文件 = 下次 Beat 从 config 干净加载。
    """
    removed = 0
    for pat in ("celerybeat-schedule", "celerybeat-schedule.db",
                "celerybeat-schedule.bak", "celerybeat-schedule.dat",
                "celerybeat-schedule.dir"):
        p = _PROJECT_ROOT / pat
        if p.exists():
            try:
                p.unlink()
                removed += 1
            except Exception as e:
                logger.warning(f"[scheduler] 删 {pat} 失败：{e}")
    return removed


def _restart_beat() -> dict:
    """杀旧 + 清状态 + 启新，返回操作结果。"""
    killed = _kill_beat()
    time.sleep(0.5)
    cleaned = _clean_beat_state()
    new_pid = _start_beat()
    return {"killed": killed, "cleaned_state_files": cleaned, "new_pid": new_pid, "ok": new_pid is not None}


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
