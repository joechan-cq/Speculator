"""
Agent 日志服务
提供 Agent 日志的查询、分析等功能
"""

from typing import Dict, List, Optional, Any
import logging
from pathlib import Path
from datetime import datetime
import re

from src.monitor.logger import LOG_ROOT, get_services_logger

logger = get_services_logger()


class AgentLogService:
    """Agent 日志服务"""
    
    def __init__(self):
        """初始化日志服务"""
        self.log_root = LOG_ROOT / "agent"
    
    def get_sessions(self, date: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取所有会话列表
        
        Args:
            date: 日期（YYYY-MM-DD），不指定则返回所有
            
        Returns:
            会话列表，每个会话包含：
            - session_id: 会话 ID
            - start_time: 开始时间
            - end_time: 结束时间
            - input: 用户输入
            - iterations: 迭代次数
            - tools_used: 使用的工具数
            - has_error: 是否有错误
        """
        if not self.log_root.exists():
            return []
        
        # 读取日志文件
        log_file = self.log_root / "agent.log"
        if not log_file.exists():
            return []
        
        sessions = {}
        current_session = None
        
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            i = 0
            while i < len(lines):
                line = lines[i]
                
                # 匹配会话开始
                start_match = re.search(
                    r'\[SESSION (\d+)\] Agent 执行开始 \| 输入：',
                    line
                )
                if start_match:
                    session_id = start_match.group(1)
                    timestamp = self._extract_timestamp(line)
                    
                    # 读取下一行作为输入内容
                    input_text = ""
                    if i + 1 < len(lines):
                        input_text = lines[i + 1].strip()
                        i += 1
                    
                    current_session = {
                        "session_id": session_id,
                        "start_time": timestamp,
                        "input": input_text,
                        "iterations": 0,
                        "tools_used": 0,
                        "has_error": False,
                        "end_time": None
                    }
                    sessions[session_id] = current_session
                    i += 1
                    continue
                
                # 匹配迭代信息
                if current_session:
                    iter_match = re.search(
                        r'\[SESSION (\d+)\] \[ITERATION (\d+)\]',
                        line
                    )
                    if iter_match and iter_match.group(1) == current_session["session_id"]:
                        current_session["iterations"] = int(iter_match.group(2))
                    
                    # 匹配工具调用
                    tool_match = re.search(
                        r'\[SESSION (\d+)\] \[TOOL CALL\]',
                        line
                    )
                    if tool_match and tool_match.group(1) == current_session["session_id"]:
                        current_session["tools_used"] += 1
                    
                    # 匹配错误
                    error_match = re.search(
                        r'\[SESSION (\d+)\] (?:Agent 执行失败|TOOL ERROR)',
                        line
                    )
                    if error_match and error_match.group(1) == current_session["session_id"]:
                        current_session["has_error"] = True
                    
                    # 匹配完成
                    complete_match = re.search(
                        r'\[SESSION (\d+)\] Agent 执行完成',
                        line
                    )
                    if complete_match and complete_match.group(1) == current_session["session_id"]:
                        current_session["end_time"] = self._extract_timestamp(line)
                
                i += 1
            
            # 转换为列表并排序
            session_list = list(sessions.values())
            session_list.sort(key=lambda x: x["start_time"], reverse=True)
            
            # 按日期过滤
            if date:
                session_list = [
                    s for s in session_list 
                    if s["start_time"].startswith(date)
                ]
            
            return session_list
            
        except Exception as e:
            logger.error(f"读取会话列表失败：{e}")
            return []
    
    def get_session_detail(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话详细信息
        
        Args:
            session_id: 会话 ID
            
        Returns:
            会话详细信息，包含完整的对话和工具调用记录
        """
        if not self.log_root.exists():
            return None
        
        log_file = self.log_root / "agent.log"
        if not log_file.exists():
            return None
        
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            session_lines = []
            in_session = False
            
            for line in lines:
                if f"[SESSION {session_id}]" in line:
                    in_session = True
                    session_lines.append(line)
                elif in_session:
                    # 检查是否是另一个会话的开始
                    if re.search(r'\[SESSION \d+\] Agent 执行开始', line):
                        break
                    session_lines.append(line)
            
            if not session_lines:
                return None
            
            # 解析会话详情
            detail = {
                "session_id": session_id,
                "logs": [],
                "user_input": None,
                "ai_response": None,
                "tool_calls": [],
                "iterations": 0,
                "has_error": False
            }
            
            for line in session_lines:
                timestamp = self._extract_timestamp(line)
                level = self._extract_level(line)
                
                # 用户输入
                input_match = re.search(r'\[SESSION \d+\] \[USER\] (.+)', line)
                if input_match:
                    detail["user_input"] = input_match.group(1)
                
                # AI 响应
                response_match = re.search(r'\[SESSION \d+\] \[AI RESPONSE\] (.+)', line)
                if response_match:
                    detail["ai_response"] = response_match.group(1)
                
                # 工具调用
                tool_call_match = re.search(
                    r'\[SESSION \d+\] \[TOOL CALL\] 调用工具：(\S+) \| 参数：(.+)',
                    line
                )
                if tool_call_match:
                    detail["tool_calls"].append({
                        "tool": tool_call_match.group(1),
                        "arguments": tool_call_match.group(2),
                        "timestamp": timestamp
                    })
                
                # 工具结果
                tool_result_match = re.search(
                    r'\[SESSION \d+\] \[TOOL RESULT\] 工具 (\S+) 执行成功',
                    line
                )
                if tool_result_match:
                    # 更新最后一个工具调用的结果
                    if detail["tool_calls"]:
                        detail["tool_calls"][-1]["result"] = "执行成功"
                
                # 迭代次数
                iter_match = re.search(r'\[SESSION \d+\] \[ITERATION (\d+)\]', line)
                if iter_match:
                    detail["iterations"] = max(detail["iterations"], int(iter_match.group(1)))
                
                # 错误
                if '[ERROR]' in line or '执行失败' in line:
                    detail["has_error"] = True
                
                # 添加到日志列表
                detail["logs"].append({
                    "timestamp": timestamp,
                    "level": level,
                    "message": line.strip()
                })
            
            return detail
            
        except Exception as e:
            logger.error(f"读取会话详情失败：{e}")
            return None
    
    def get_stats(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            统计信息字典
        """
        sessions = self.get_sessions()
        
        total_sessions = len(sessions)
        total_tools_used = sum(s["tools_used"] for s in sessions)
        total_iterations = sum(s["iterations"] for s in sessions)
        error_sessions = sum(1 for s in sessions if s["has_error"])
        
        # 按日期统计
        daily_stats = {}
        for session in sessions:
            date = session["start_time"][:10]  # YYYY-MM-DD
            if date not in daily_stats:
                daily_stats[date] = {
                    "sessions": 0,
                    "tools_used": 0,
                    "errors": 0
                }
            daily_stats[date]["sessions"] += 1
            daily_stats[date]["tools_used"] += session["tools_used"]
            if session["has_error"]:
                daily_stats[date]["errors"] += 1
        
        return {
            "total_sessions": total_sessions,
            "total_tools_used": total_tools_used,
            "total_iterations": total_iterations,
            "error_sessions": error_sessions,
            "success_rate": (total_sessions - error_sessions) / total_sessions * 100 if total_sessions > 0 else 0,
            "avg_tools_per_session": total_tools_used / total_sessions if total_sessions > 0 else 0,
            "avg_iterations_per_session": total_iterations / total_sessions if total_sessions > 0 else 0,
            "daily_stats": daily_stats
        }
    
    def _extract_timestamp(self, line: str) -> str:
        """从日志行中提取时间戳"""
        match = re.search(r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d+)\]', line)
        return match.group(1) if match else ""
    
    def _extract_level(self, line: str) -> str:
        """从日志行中提取日志级别"""
        for level in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            if f'[{level}]' in line:
                return level
        return 'INFO'


# 全局实例
agent_log_service = AgentLogService()
