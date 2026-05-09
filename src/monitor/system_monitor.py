"""
系统监控模块
提供系统服务监控、心跳管理、服务控制等功能
"""
import redis
import psutil
import subprocess
import os
from datetime import datetime
from typing import Dict, Any, Optional, cast
from config import get_config
from src.storage.redis_client import get_redis_client

config = get_config()

# Redis 客户端
redis_client = get_redis_client(db=0)

# 心跳配置
HEARTBEAT_KEY = "system:heartbeat:{}"
HEARTBEAT_INTERVAL = 10  # 心跳间隔（秒）
HEARTBEAT_TIMEOUT = 30  # 心跳超时（秒）


def update_heartbeat(service_name: str):
    """
    更新服务心跳
    
    Args:
        service_name: 服务名称
    """
    key = HEARTBEAT_KEY.format(service_name)
    redis_client.set(key, datetime.now().isoformat(), ex=HEARTBEAT_TIMEOUT)


def get_heartbeat(service_name: str) -> Optional[str]:
    """
    获取服务心跳时间
    
    Args:
        service_name: 服务名称
        
    Returns:
        心跳时间字符串或 None
    """
    key = HEARTBEAT_KEY.format(service_name)
    # redis.get() 返回 ResponseT，但同步客户端实际返回 str 或 None
    return cast(Optional[str], redis_client.get(key))


def check_service_status_by_heartbeat(service_name: str) -> Dict[str, Any]:
    """
    通过心跳检查服务状态
    
    Args:
        service_name: 服务名称
        
    Returns:
        服务状态信息
    """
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


def get_api_service_status() -> Dict[str, Any]:
    """
    获取 API 服务状态（使用心跳检测）
    
    Returns:
        API 服务状态信息
    """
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
    """
    获取 Celery Worker 状态（使用心跳检测）
    
    Returns:
        Celery Worker 状态信息
    """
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
    """
    获取 Redis 状态
    
    Returns:
        Redis 状态信息
    """
    try:
        redis_client.ping()
        info = cast(Dict[str, Any], redis_client.info('server'))
        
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


def get_system_status() -> Dict[str, Any]:
    """
    获取所有服务状态
    
    Returns:
        系统状态信息
    """
    api_status = get_api_service_status()
    celery_status = get_celery_worker_status()
    redis_status = get_redis_status()
    
    return {
        'services': {
            'api': api_status,
            'celery': celery_status,
            'redis': redis_status
        },
        'overall_status': 'healthy' if all(
            s['status'] == 'running' 
            for s in [api_status, celery_status, redis_status]
        ) else 'unhealthy'
    }


async def stop_service(service: str) -> Dict[str, Any]:
    """
    停止服务
    
    Args:
        service: 服务名称
        
    Returns:
        操作结果
    """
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
        else:
            return {'success': False, 'message': f'未知服务：{service}'}
    
    except Exception as e:
        return {'success': False, 'message': f'停止失败：{str(e)}'}


async def start_service(service: str) -> Dict[str, Any]:
    """
    启动服务
    
    Args:
        service: 服务名称
        
    Returns:
        操作结果
    """
    try:
        if service == 'api':
            # 检查是否已在运行（通过心跳）
            api_status = check_service_status_by_heartbeat('api')
            if api_status['status'] == 'running':
                return {'success': False, 'message': 'API 服务已在运行'}
            
            # 获取项目根目录
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../'))
            
            # 启动命令
            cmd = [
                'python', '-m', 'uvicorn', 
                'services.api.app:app',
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
            
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../'))
            
            cmd = [
                'celery', '-A', 'services.celery_config',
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
        else:
            return {'success': False, 'message': f'未知服务：{service}'}
    
    except Exception as e:
        return {'success': False, 'message': f'启动失败：{str(e)}'}


def health_check() -> Dict[str, Any]:
    """
    健康检查
    
    Returns:
        健康检查结果
    """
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
