"""
统一日志配置模块
提供统一的日志记录功能
"""
import logging
import os
import sys
import time
from pathlib import Path
from logging.handlers import TimedRotatingFileHandler
import colorlog


class WindowsSafeTimedRotatingFileHandler(TimedRotatingFileHandler):
    """Windows 兼容的日志轮转 Handler。
    
    Windows 不允许重命名被其他进程打开的文件，因此需要在轮转前
    先关闭文件流，重命名后再重新打开。
    """

    def doRollover(self):
        if self.stream:
            self.stream.close()
            self.stream = None

        # 计算目标文件名（使用 time.localtime 替代 self.converter）
        current_time = int(self.rolloverAt - self.interval)
        time_tuple = time.localtime(current_time)
        dfn = self.rotation_filename(self.baseFilename + "." + time.strftime(self.suffix, time_tuple))

        if os.path.exists(dfn):
            try:
                os.remove(dfn)
            except PermissionError:
                pass

        try:
            self.rotate(self.baseFilename, dfn)
        except PermissionError:
            # Windows 下文件可能被其他进程占用，跳过轮转
            pass

        self.mode = 'a'
        self.stream = self._open()

        if self.backupCount > 0:
            for s in self.getFilesToDelete():
                try:
                    os.remove(s)
                except PermissionError:
                    pass

# 日志根目录（项目根目录下）
LOG_ROOT = Path("logs")

# 确保日志目录存在
LOG_ROOT.mkdir(parents=True, exist_ok=True)


# 彩色日志格式配置
COLOR_CONFIG = {
    'DEBUG': 'green',
    'INFO': 'cyan',
    'WARNING': 'yellow',
    'ERROR': 'red',
    'CRITICAL': 'bold_red',
}


class Logger:
    """统一日志记录器"""
    
    # 日志级别映射
    LEVELS = {
        'debug': logging.DEBUG,
        'info': logging.INFO,
        'warning': logging.WARNING,
        'error': logging.ERROR,
        'critical': logging.CRITICAL
    }
    
    # 类级别共享的格式器
    _color_formatter = None
    _normal_formatter = None
    
    def __init__(self, module_name: str, level: str = 'info', 
                 log_to_file: bool = True, log_to_console: bool = True):
        """
        初始化日志记录器
        
        Args:
            module_name: 模块名称（如：collector, market_data）
            level: 日志级别（debug/info/warning/error/critical）
            log_to_file: 是否记录到文件
            log_to_console: 是否输出到控制台
        """
        self.module_name = module_name
        self.logger = logging.getLogger(module_name)
        self.logger.setLevel(self.LEVELS.get(level.lower(), logging.INFO))
        
        # 避免重复添加 handler
        if self.logger.handlers:
            return
        
        # 初始化格式器（只在第一次创建时初始化）
        if Logger._color_formatter is None or Logger._normal_formatter is None:
            # 彩色格式（仅用于控制台）
            Logger._color_formatter = colorlog.ColoredFormatter(
                   fmt='[%(log_color)s%(levelname)s%(reset)s] '
                       '[%(cyan)s%(name)s%(reset)s] '
                       '[%(cyan)sPID:%(process)d%(reset)s] - '
                       '%(log_color)s%(message)s',
                   datefmt='%Y-%m-%d %H:%M:%S',
                   log_colors=COLOR_CONFIG
               )

            # 普通格式（用于文件和控制台无 colorlog 时）
            Logger._normal_formatter = logging.Formatter(
                fmt='[%(asctime)s.%(msecs)03d] [%(levelname)s] [%(name)s] [%(process)d] - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
        
        # 控制台 handler
        if log_to_console:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(self.LEVELS.get(level.lower(), logging.INFO))
            console_handler.setFormatter(Logger._color_formatter)
            self.logger.addHandler(console_handler)
        
        # 文件 handler
        if log_to_file:
            # 创建模块日志目录
            module_log_dir = LOG_ROOT / module_name
            module_log_dir.mkdir(parents=True, exist_ok=True)
            
            # 日志文件路径
            log_file = module_log_dir / f"{module_name}.log"
            
            # 按时间轮转的 FileHandler（每天一个文件）
            file_handler = WindowsSafeTimedRotatingFileHandler(
                filename=log_file,
                when='D',
                interval=1,
                backupCount=30,  # 保留 30 天
                encoding='utf-8'
            )
            file_handler.setLevel(self.LEVELS.get(level.lower(), logging.INFO))
            file_handler.setFormatter(Logger._normal_formatter)
            self.logger.addHandler(file_handler)
    
    def debug(self, msg: str):
        """调试日志"""
        self.logger.debug(msg)
    
    def info(self, msg: str):
        """信息日志"""
        self.logger.info(msg)
    
    def warning(self, msg: str):
        """警告日志"""
        self.logger.warning(msg)
    
    def error(self, msg: str, exc_info: bool = False):
        """错误日志"""
        self.logger.error(msg, exc_info=exc_info)
    
    def critical(self, msg: str, exc_info: bool = False):
        """严重错误日志"""
        self.logger.critical(msg, exc_info=exc_info)
    
    def exception(self, msg: str):
        """异常日志（自动包含堆栈信息）"""
        self.logger.exception(msg)


# ===== 快捷函数 =====

def get_logger(module_name: str, level: str = 'info') -> Logger:
    """
    获取日志记录器
    
    Args:
        module_name: 模块名称
        level: 日志级别
        
    Returns:
        Logger: 日志记录器实例
    """
    return Logger(module_name, level)


def get_collector_logger(level: str = 'info') -> Logger:
    """获取新闻采集模块日志记录器"""
    return get_logger('collector', level)


def get_market_data_logger(level: str = 'info') -> Logger:
    """获取行情数据模块日志记录器"""
    return get_logger('market_data', level)


def get_storage_logger(level: str = 'info') -> Logger:
    """获取存储模块日志记录器"""
    return get_logger('storage', level)


def get_mobile_control_logger(level: str = 'info') -> Logger:
    """获取移动端控制模块日志记录器"""
    return get_logger('mobile_control', level)


def get_system_logger(level: str = 'info') -> Logger:
    """获取系统日志记录器"""
    return get_logger('system', level)


def get_predictor_logger(level: str = 'info') -> Logger:
    """获取预测模块日志记录器"""
    return get_logger('predictor', level)


def get_services_logger(level: str = 'info') -> Logger:
    """获取 services 模块日志记录器"""
    return get_logger('services', level)


def get_sentiment_logger(level: str = 'info') -> Logger:
    """获取情绪分析模块日志记录器"""
    return get_logger('sentiment', level)


def get_agent_logger(level: str = 'info') -> Logger:
    """获取 Agent 模块日志记录器"""
    return get_logger('agent', level)


def get_token_usage_logger(level: str = 'info') -> Logger:
    """获取 Token 用量日志记录器（记录每次 LLM 调用的 token 消耗）"""
    return get_logger('token_usage', level)


def get_sub_agent_logger(level: str = 'debug') -> Logger:
    """获取 AndroidSubAgent 专用日志记录器（输出到 sub_agent.log）"""
    return get_logger('sub_agent', level)


# 模块级别的快捷 logger
collector_logger = get_collector_logger()
market_data_logger = get_market_data_logger()
storage_logger = get_storage_logger()
mobile_control_logger = get_mobile_control_logger()
system_logger = get_system_logger()
predictor_logger = get_predictor_logger()
services_logger = get_services_logger()
sentiment_logger = get_sentiment_logger()
agent_logger = get_agent_logger()
token_usage_logger = get_token_usage_logger()
daily_report_logger = get_logger('daily_report')
daily_report_task_logger = get_logger('daily_report_task')
