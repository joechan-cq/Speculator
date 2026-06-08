"""
日志服务层（API 适配层）
负责衔接前端 API 和下层 monitor/logger 模块
提供日志查询、清理等功能
"""
import os
import re
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from src.monitor.logger import LOG_ROOT


class LogService:
    """日志服务"""
    
    # 支持的模块列表
    SUPPORTED_MODULES = [
        'agent',
        'collector',
        'sentiment',
        'market_data',
        'storage',
        'mobile_control',
        'system',
        'predictor',
        'services',
        'daily_report',
        'daily_report_task'
    ]
    
    def __init__(self):
        self.log_root = LOG_ROOT
    
    def get_modules(self) -> List[str]:
        """
        获取所有有日志的模块
        
        Returns:
            List[str]: 模块名称列表
        """
        modules = []
        if not self.log_root.exists():
            return modules
        
        for item in self.log_root.iterdir():
            if item.is_dir() and item.name in self.SUPPORTED_MODULES:
                modules.append(item.name)
        
        return sorted(modules)
    
    def get_log_dates(self, module_name: str) -> List[str]:
        """
        获取指定模块的日志日期列表
        
        Args:
            module_name: 模块名称
            
        Returns:
            List[str]: 日期列表（YYYY-MM-DD 格式）
        """
        if module_name not in self.SUPPORTED_MODULES:
            return []
        
        module_dir = self.log_root / module_name
        if not module_dir.exists():
            return []
        
        dates = set()
        
        # 匹配日志文件：module.log 或 module.log.YYYY-MM-DD
        pattern = re.compile(rf'^{module_name}\.log(\.(\d{{4}}-\d{{2}}-\d{{2}}))?$')
        
        for file in module_dir.iterdir():
            if file.is_file():
                match = pattern.match(file.name)
                if match:
                    date_str = match.group(2)
                    if date_str:
                        dates.add(date_str)
                    else:
                        # 当前日志文件，使用今天日期
                        dates.add(datetime.now().strftime('%Y-%m-%d'))
        
        return sorted(list(dates), reverse=True)
    
    def get_log_content(
        self,
        module_name: str,
        date: Optional[str] = None,
        level: Optional[str] = None,
        keyword: Optional[str] = None,
        lines: int = 1000,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        获取日志内容
        
        Args:
            module_name: 模块名称
            date: 日期（YYYY-MM-DD 格式），不指定则读取最新日志
            level: 日志级别过滤（DEBUG/INFO/WARNING/ERROR/CRITICAL）
            keyword: 关键词过滤
            lines: 返回行数
            offset: 偏移量（用于分页）
            
        Returns:
            Dict: 包含日志内容和统计信息
        """
        if module_name not in self.SUPPORTED_MODULES:
            return {
                'success': False,
                'error': f'不支持的模块：{module_name}'
            }
        
        module_dir = self.log_root / module_name
        if not module_dir.exists():
            return {
                'success': False,
                'error': f'模块日志目录不存在：{module_name}'
            }
        
        # 确定日志文件
        if date:
            # 如果是今天的日期，读取当前日志文件
            today = datetime.now().strftime('%Y-%m-%d')
            if date == today:
                log_file = module_dir / f'{module_name}.log'
            else:
                log_file = module_dir / f'{module_name}.log.{date}'
        else:
            log_file = module_dir / f'{module_name}.log'
        
        if not log_file.exists():
            return {
                'success': False,
                'error': f'日志文件不存在：{log_file.name}'
            }
        
        # 读取日志内容
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
        except Exception as e:
            return {
                'success': False,
                'error': f'读取日志文件失败：{str(e)}'
            }
        
        # 日志级别优先级（数字越大级别越高）
        LEVEL_PRIORITY = {
            'DEBUG': 0,
            'INFO': 1,
            'WARNING': 2,
            'ERROR': 3,
            'CRITICAL': 4
        }
        
        # 过滤日志
        filtered_lines = []
        level_counts = {
            'DEBUG': 0,
            'INFO': 0,
            'WARNING': 0,
            'ERROR': 0,
            'CRITICAL': 0
        }
        
        # 确定过滤的最低级别
        min_priority = LEVEL_PRIORITY.get(level.upper(), 0) if level else 0
        
        for line in all_lines:
            # 统计各级别数量
            for lvl in level_counts:
                if f'[{lvl}]' in line:
                    level_counts[lvl] += 1
                    break
            
            # 级别过滤（>= 关系）
            if level:
                line_level = None
                for lvl, priority in LEVEL_PRIORITY.items():
                    if f'[{lvl}]' in line:
                        line_level = priority
                        break
                
                if line_level is None or line_level < min_priority:
                    continue
            
            # 关键词过滤
            if keyword and keyword.lower() not in line.lower():
                continue
            
            filtered_lines.append(line.strip())
        
        total_lines = len(filtered_lines)
        
        # 分页
        paginated_lines = filtered_lines[offset:offset + lines]
        
        return {
            'success': True,
            'module': module_name,
            'date': date or datetime.now().strftime('%Y-%m-%d'),
            'file': log_file.name,
            'total_lines': total_lines,
            'level_counts': level_counts,
            'lines': paginated_lines,
            'has_more': offset + lines < total_lines
        }
    
    def clear_logs(
        self,
        module_name: Optional[str] = None,
        date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        清理日志文件
        
        Args:
            module_name: 模块名称，不指定则清理所有模块
            date: 日期，不指定则清理该模块所有日志
            
        Returns:
            Dict: 清理结果
        """
        cleared_files = []
        errors = []
        
        modules_to_clear = [module_name] if module_name else self.SUPPORTED_MODULES
        
        for mod in modules_to_clear:
            if mod not in self.SUPPORTED_MODULES:
                errors.append(f'不支持的模块：{mod}')
                continue
            
            module_dir = self.log_root / mod
            if not module_dir.exists():
                continue
            
            # 匹配日志文件
            if date:
                pattern = re.compile(rf'^{mod}\.log\.{re.escape(date)}$')
            else:
                pattern = re.compile(rf'^{mod}\.log(\.\d{{4}}-\d{{2}}-\d{{2}})?$')
            
            for file in module_dir.iterdir():
                if file.is_file() and pattern.match(file.name):
                    try:
                        file.unlink()
                        cleared_files.append(str(file))
                    except Exception as e:
                        errors.append(f'删除文件失败 {file.name}：{str(e)}')
        
        return {
            'success': len(errors) == 0,
            'cleared_files': cleared_files,
            'cleared_count': len(cleared_files),
            'errors': errors
        }
    
    def get_log_stats(self) -> Dict[str, Any]:
        """
        获取日志统计信息
        
        Returns:
            Dict: 统计信息
        """
        stats = {}
        
        for module in self.SUPPORTED_MODULES:
            module_dir = self.log_root / module
            if not module_dir.exists():
                continue
            
            files = list(module_dir.glob(f'{module}.log*'))
            total_size = sum(f.stat().st_size for f in files if f.is_file())
            
            stats[module] = {
                'file_count': len(files),
                'total_size': total_size,
                'total_size_mb': round(total_size / 1024 / 1024, 2)
            }
        
        return stats
