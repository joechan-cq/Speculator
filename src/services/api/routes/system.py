"""
系统管理 API - 服务状态检测和控制
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import redis
import subprocess
import os
import signal
import psutil
import time
from datetime import datetime
from config import get_config

router = APIRouter()

# 配置管理器
config = get_config()

# Redis 客户端
redis_client = redis.Redis(host='localhost', port=config.ports.redis, db=0, decode_responses=True)

# 心跳记录存储
HEARTBEAT_KEY = "system:heartbeat:{}"
HEARTBEAT_INTERVAL = 10  # 心跳间隔（秒）
HEARTBEAT_TIMEOUT = 30  # 心跳超时（秒）


def update_heartbeat(service_name: str):
    """更新服务心跳"""
    key = HEARTBEAT_KEY.format(service_name)
    redis_client.set(key, datetime.now().isoformat(), ex=HEARTBEAT_TIMEOUT)


def get_heartbeat(service_name: str) -> Optional[str]:
    """获取服务心跳时间"""
    key = HEARTBEAT_KEY.format(service_name)
    return redis_client.get(key)


def check_service_status_by_heartbeat(service_name: str) -> Dict[str, Any]:
    """通过心跳检查服务状态"""
    last_heartbeat = get_heartbeat(service_name)
    
    if last_heartbeat:
        heartbeat_time = datetime.fromisoformat(last_heartbeat)
        time_diff = (datetime.now() - heartbeat_time).total_seconds()
        
        if time_diff < HEARTBEAT_TIMEOUT:
            return {
                'name': service_name,
                'status': 'running',
                'last_heartbeat': last_heartbeat,
                'error': None
            }
    
    return {
        'name': service_name,
        'status': 'stopped',
        'last_heartbeat': None,
        'error': None
    }


class ServiceControl(BaseModel):
    """服务控制请求"""
    action: str  # start, stop, restart


class ServiceStatus(BaseModel):
    """服务状态"""
    name: str
    status: str  # running, stopped, error
    pid: Optional[int] = None
    port: Optional[int] = None
    uptime: Optional[str] = None
    error: Optional[str] = None


def get_api_service_status() -> Dict[str, Any]:
    """获取 API 服务状态（使用心跳检测）"""
    status = check_service_status_by_heartbeat('api')
    
    if status['status'] == 'running':
        # 获取当前进程信息
        current_pid = os.getpid()
        try:
            proc = psutil.Process(current_pid)
            created_time = proc.create_time()
            uptime = str(datetime.now() - datetime.fromtimestamp(created_time))
            uptime = uptime.split('.')[0]  # 去掉微秒
            
            status['pid'] = current_pid
            status['port'] = config.ports.api
            status['uptime'] = uptime
        except Exception:
            status['pid'] = current_pid
            status['port'] = config.ports.api
            status['uptime'] = None
    
    return status


def get_celery_worker_status() -> Dict[str, Any]:
    """获取 Celery Worker 状态（使用心跳检测）"""
    status = check_service_status_by_heartbeat('celery')
    
    if status['status'] == 'running':
        # 尝试获取 Celery worker 进程信息
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                cmdline = ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else ''
                if 'celery' in cmdline.lower() and 'worker' in cmdline.lower():
                    created_time = proc.create_time()
                    uptime = str(datetime.now() - datetime.fromtimestamp(created_time))
                    uptime = uptime.split('.')[0]
                    
                    status['pid'] = proc.pid
                    status['uptime'] = uptime
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    
    return status


def get_redis_status() -> Dict[str, Any]:
    """获取 Redis 状态"""
    try:
        redis_client.ping()
        info = redis_client.info('server')
        
        return {
            'name': 'Redis',
            'status': 'running',
            'pid': None,
            'port': config.ports.redis,
            'uptime': info.get('uptime_in_seconds', 0),
            'version': info.get('redis_version', 'unknown'),
            'error': None
        }
    except redis.ConnectionError as e:
        return {
            'name': 'Redis',
            'status': 'stopped',
            'pid': None,
            'port': config.ports.redis,
            'uptime': None,
            'error': str(e)
        }


@router.get("/system/status")
async def get_system_status():
    """获取所有服务状态"""
    return {
        'services': {
            'api': get_api_service_status(),
            'celery': get_celery_worker_status(),
            'redis': get_redis_status()
        },
        'overall_status': 'healthy' if all(
            s['status'] == 'running' 
            for s in [get_api_service_status(), get_celery_worker_status(), get_redis_status()]
        ) else 'unhealthy'
    }


@router.post("/system/control")
async def control_service(service: str, control: ServiceControl):
    """控制服务（启动/停止/重启）"""
    
    if service not in ['api', 'celery']:
        raise HTTPException(status_code=400, detail="不支持的服务类型")
    
    action = control.action
    
    if action == 'stop':
        return await stop_service(service)
    elif action == 'start':
        return await start_service(service)
    elif action == 'restart':
        await stop_service(service)
        import asyncio
        await asyncio.sleep(2)  # 等待 2 秒
        return await start_service(service)
    else:
        raise HTTPException(status_code=400, detail="不支持的操作")


async def stop_service(service: str) -> Dict[str, Any]:
    """停止服务"""
    try:
        if service == 'api':
            # 清除 API 心跳
            redis_client.delete("system:heartbeat:api")
            
            # 找到并终止当前 API 进程（除了自己）
            current_pid = os.getpid()
            api_port = config.ports.api
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else ''
                    if 'uvicorn' in cmdline.lower() and str(api_port) in cmdline and proc.pid != current_pid:
                        proc.terminate()
                        return {'success': True, 'message': 'API 服务已停止'}
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # 如果没有找到其他 uvicorn 进程，尝试杀死指定端口的进程
            import subprocess
            subprocess.run(['lsof', f'-ti:{api_port}', '|', 'xargs', 'kill', '-9'], shell=True)
            return {'success': True, 'message': 'API 服务已停止'}
        
        elif service == 'celery':
            # 清除 Celery 心跳
            redis_client.delete("system:heartbeat:celery")
            
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else ''
                    if 'celery' in cmdline.lower() and 'worker' in cmdline.lower():
                        proc.terminate()
                        return {'success': True, 'message': 'Celery Worker 已停止'}
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return {'success': False, 'message': 'Celery Worker 未运行'}
    
    except Exception as e:
        return {'success': False, 'message': f'停止失败：{str(e)}'}


async def start_service(service: str) -> Dict[str, Any]:
    """启动服务"""
    try:
        if service == 'api':
            # 检查是否已在运行（通过心跳）
            api_status = check_service_status_by_heartbeat('api')
            if api_status['status'] == 'running':
                return {'success': False, 'message': 'API 服务已在运行'}
            
            # 获取项目根目录
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../../'))
            
            # 启动命令
            cmd = [
                'python', '-m', 'uvicorn', 
                'src.services.api.app:app',
                '--host', '0.0.0.0',
                '--port', str(config.ports.api)
            ]
            
            # 在后台启动进程
            process = subprocess.Popen(
                cmd,
                cwd=project_root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
            
            return {'success': True, 'message': 'API 服务已启动', 'pid': process.pid}
        
        elif service == 'celery':
            # 检查是否已在运行（通过心跳）
            celery_status = check_service_status_by_heartbeat('celery')
            if celery_status['status'] == 'running':
                return {'success': False, 'message': 'Celery Worker 已在运行'}
            
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../../../'))
            
            cmd = [
                'celery', '-A', 'src.services.celery_config',
                'worker', '--loglevel=info', '-Q', 'collector'
            ]
            
            process = subprocess.Popen(
                cmd,
                cwd=project_root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
            
            return {'success': True, 'message': 'Celery Worker 已启动', 'pid': process.pid}
    
    except Exception as e:
        return {'success': False, 'message': f'启动失败：{str(e)}'}


@router.post("/system/heartbeat")
async def register_heartbeat(service: str):
    """服务注册心跳"""
    if service not in ['api', 'celery']:
        raise HTTPException(status_code=400, detail="不支持的服务类型")
    
    update_heartbeat(service)
    return {
        'success': True,
        'message': f'{service} 心跳已注册',
        'timestamp': datetime.now().isoformat()
    }


@router.get("/system/health")
async def health_check():
    """健康检查"""
    status = {
        'api': 'healthy',
        'redis': 'healthy',
        'celery': 'healthy'
    }
    
    # 检查 Redis
    try:
        redis_client.ping()
    except:
        status['redis'] = 'unhealthy'
    
    # 检查 Celery（使用心跳检测）
    celery_status = check_service_status_by_heartbeat('celery')
    if celery_status['status'] != 'running':
        status['celery'] = 'unhealthy'
    
    overall = 'healthy' if all(v == 'healthy' for v in status.values()) else 'unhealthy'
    
    return {
        'status': overall,
        'services': status
    }
