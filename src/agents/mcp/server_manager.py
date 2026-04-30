"""
MCP Server Manager - MCP 服务器进程管理器

负责：
1. 启动 MCP Server 进程
2. 监控 MCP Server 状态
3. 停止 MCP Server 进程
4. 清理 MCP Server 资源
"""

import subprocess
import signal
import atexit
from typing import Dict, List, Any, Optional
from pathlib import Path

from ...monitor.logger import get_agent_logger

logger = get_agent_logger()


class MCPServerManager:
    """MCP Server 进程管理器"""
    
    _instance = None
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.servers: Dict[str, Any] = {}  # {server_name: {"process": Popen, "port": int, "pid": int}}
        self._register_shutdown_handler()
    
    def start_server(
        self,
        name: str,
        command: str,
        args: List[str],
        port: Optional[int] = None,
        cwd: Optional[str] = None
    ) -> bool:
        """
        启动 MCP Server 进程
        
        Args:
            name: Server 名称
            command: 启动命令
            args: 命令参数列表
            port: 端口号（可选，用于日志）
            cwd: 工作目录（可选）
        
        Returns:
            bool: 启动是否成功
        """
        try:
            # 检查是否已经启动
            if name in self.servers:
                logger.warning(f"MCP Server '{name}' 已经启动，跳过")
                return True
            
            # 构建完整命令
            full_command = [command] + args
            
            logger.info(f"🚀 正在启动 MCP Server: {name}")
            logger.info(f"   命令：{' '.join(full_command)}")
            if port:
                logger.info(f"   端口：{port}")
            
            # 启动进程（使用 DEVNULL 避免管道阻塞）
            import os
            process = subprocess.Popen(
                full_command,
                cwd=cwd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True  # 创建新会话，避免父进程退出时子进程被杀死
            )
            
            # 记录进程信息
            self.servers[name] = {
                "process": process,
                "port": port,
                "pid": process.pid,
                "command": full_command
            }
            
            logger.info(f"✅ MCP Server '{name}' 已启动 (PID: {process.pid})")
            return True
            
        except Exception as e:
            logger.error(f"❌ 启动 MCP Server '{name}' 失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    def stop_server(self, name: str) -> bool:
        """
        停止 MCP Server 进程
        
        Args:
            name: Server 名称
        
        Returns:
            bool: 停止是否成功
        """
        if name not in self.servers:
            logger.warning(f"MCP Server '{name}' 未运行")
            return False
        
        server_info = self.servers[name]
        process = server_info["process"]
        
        try:
            logger.info(f"⏹️  正在停止 MCP Server: {name} (PID: {process.pid})")
            
            # 发送 SIGTERM
            process.terminate()
            
            # 等待进程结束（最多 5 秒）
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning(f"MCP Server '{name}' 未响应 SIGTERM，强制停止...")
                process.kill()
                process.wait()
            
            logger.info(f"✅ MCP Server '{name}' 已停止")
            
            # 从注册表中移除
            del self.servers[name]
            return True
            
        except Exception as e:
            logger.error(f"❌ 停止 MCP Server '{name}' 失败：{e}")
            return False
    
    def stop_all_servers(self):
        """停止所有 MCP Server 进程"""
        if not self.servers:
            logger.info("没有运行中的 MCP Server")
            return
        
        logger.info("=" * 60)
        logger.info(f"正在停止 {len(self.servers)} 个 MCP Server...")
        logger.info("=" * 60)
        
        # 停止所有服务器
        server_names = list(self.servers.keys())
        for name in server_names:
            self.stop_server(name)
        
        logger.info("=" * 60)
        logger.info("所有 MCP Server 已停止")
        logger.info("=" * 60)
    
    def get_server_status(self, name: str) -> Optional[Dict[str, Any]]:
        """
        获取 Server 状态
        
        Args:
            name: Server 名称
        
        Returns:
            Server 状态信息，如果不存在则返回 None
        """
        if name not in self.servers:
            return None
        
        server_info = self.servers[name]
        process = server_info["process"]
        port = server_info["port"]
        
        # 方法 1: 检查进程是否还在运行
        is_running = process.poll() is None
        
        # 方法 2: 如果进程显示未运行，但配置了端口，检查端口是否被占用
        if not is_running and port:
            try:
                import socket
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                result = sock.connect_ex(('localhost', port))
                sock.close()
                is_running = (result == 0)  # 端口可连接说明服务在运行
            except Exception:
                pass
        
        return {
            "name": name,
            "pid": server_info["pid"],
            "port": server_info["port"],
            "running": is_running,
            "command": server_info["command"]
        }
    
    def get_all_status(self) -> List[Dict[str, Any]]:
        """获取所有 Server 状态"""
        status_list = []
        for name in self.servers:
            status = self.get_server_status(name)
            if status:
                status_list.append(status)
        return status_list
    
    def _register_shutdown_handler(self):
        """注册关闭处理器"""
        atexit.register(self.stop_all_servers)


# 全局单例
global_mcp_server_manager = MCPServerManager()
