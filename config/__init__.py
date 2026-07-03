"""
配置管理模块
"""
import yaml
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field


@dataclass
class DatabaseConfig:
    """数据库配置"""
    path: str = "data/speculator.db"


@dataclass
class LoggerRotationConfig:
    """日志轮转配置"""
    when: str = "D"
    interval: int = 1
    backup_count: int = 30


@dataclass
class LoggerConfig:
    """日志配置"""
    root_dir: str = "logs"
    level: str = "info"
    log_to_file: bool = True
    log_to_console: bool = True
    rotation: LoggerRotationConfig = field(default_factory=LoggerRotationConfig)


@dataclass
class CacheTTLConfig:
    """缓存时长配置"""
    realtime_quote: int = 60
    kline_minute: int = 30
    kline_day: int = 300
    kline_week: int = 600
    kline_month: int = 600
    basic_info: int = 86400
    sector_list: int = 3600
    sector_constituents: int = 1800
    financial_report: int = 604800
    default: int = 300


@dataclass
class CacheConfig:
    """缓存配置"""
    enabled: bool = True
    dir: str = "data/cache/market_data"
    max_size: int = 10000
    persistence: bool = True
    ttl: CacheTTLConfig = field(default_factory=CacheTTLConfig)


@dataclass
class MCPServerConfig:
    """单个 MCP Server 配置"""
    enabled: bool = True
    command: str = ""
    args: list = field(default_factory=list)
    port: Optional[int] = None


@dataclass
class MCPConfig:
    """MCP 配置"""
    enabled: bool = True
    servers: dict = field(default_factory=dict)


@dataclass
class MarketDataConfig:
    """市场数据配置"""
    default_source: str = "ths"
    cache: CacheConfig = field(default_factory=CacheConfig)


@dataclass
class PredictorConfig:
    """预测器配置"""
    model_name: str = "NeoQuasar/Kronos-small"
    max_context: int = 2048
    default_pred_len: int = 30
    temperature: float = 1.0
    top_p: float = 0.9


@dataclass
class ScrcpyConfig:
    """Scrcpy 配置"""
    max_size: int = 1080
    max_fps: int = 25
    bit_rate: str = "2M"


@dataclass
class DeviceConfig:
    """设备配置"""
    serial: Optional[str] = None
    connect_timeout: int = 10


@dataclass
class MobileControlConfig:
    """移动控制配置"""
    scrcpy: ScrcpyConfig = field(default_factory=ScrcpyConfig)
    device: DeviceConfig = field(default_factory=DeviceConfig)


@dataclass
class CollectorConfig:
    """采集器配置"""
    batch_size: int = 10
    delay_between_requests: int = 1
    max_retries: int = 3


@dataclass
class LLMConfig:
    """大模型配置"""
    provider: str = "siliconflow"
    api_key: str = ""
    model: str = "Qwen/Qwen2.5-7B-Instruct"
    base_url: str = ""
    temperature: float = 0.1
    max_tokens: int = 500
    sentiment_prompt: str = ""


@dataclass
class PortsConfig:
    """服务端口配置"""
    frontend: int = 3088
    api: int = 8188
    flower: int = 5556
    redis: int = 6379


class WeChatNotificationConfig:
    """微信通知配置"""
    def __init__(self, enabled: bool = False, admin_user_id: str = ""):
        self.enabled = enabled
        self.admin_user_id = admin_user_id


class NotificationConfig:
    """通知配置（可扩展多渠道）"""
    def __init__(self, wechat: WeChatNotificationConfig):
        self.wechat = wechat


class Config:
    """配置管理器"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径（相对于项目根目录）
        """
        if config_path is None:
            # 默认使用 config/config.yaml
            config_path_obj = Path(__file__).parent / "config.yaml"
        else:
            config_path_obj = Path(config_path)
        
        # 加载配置文件
        if config_path_obj.exists():
            with open(config_path_obj, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = {}

        # 合并 llm.yaml（含 API Key，不入 git）
        llm_path = config_path_obj.parent / "llm.yaml"
        if llm_path.exists():
            with open(llm_path, 'r', encoding='utf-8') as f:
                llm_data = yaml.safe_load(f) or {}
            for section in ('llm', 'stock_analyst_llm', 'daily_report_llm', 'trading_agent_llm'):
                if section in llm_data:
                    self._config[section] = llm_data[section]
        
        # 初始化各模块配置
        self.database = self._load_database_config()
        self.logger = self._load_logger_config()
        self.market_data = self._load_market_data_config()
        self.predictor = self._load_predictor_config()
        self.mobile_control = self._load_mobile_control_config()
        self.collector = self._load_collector_config()
        self.ports = self._load_ports_config()
        self.llm = self._load_llm_config()
        self.mcp = self._load_mcp_config()
        self.notification = self._load_notification_config()
    
    def _get_nested(self, keys: list, default=None) -> Any:
        """获取嵌套配置值"""
        value = self._config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value
    
    def _load_database_config(self) -> DatabaseConfig:
        """加载数据库配置"""
        return DatabaseConfig(
            path=self._get_nested(['database', 'path'], "data/speculator.db")
        )
    
    def _load_logger_config(self) -> LoggerConfig:
        """加载日志配置"""
        return LoggerConfig(
            root_dir=self._get_nested(['logger', 'root_dir'], "logs"),
            level=self._get_nested(['logger', 'level'], "info"),
            log_to_file=self._get_nested(['logger', 'log_to_file'], True),
            log_to_console=self._get_nested(['logger', 'log_to_console'], True),
            rotation=LoggerRotationConfig(
                when=self._get_nested(['logger', 'rotation', 'when'], "D"),
                interval=self._get_nested(['logger', 'rotation', 'interval'], 1),
                backup_count=self._get_nested(['logger', 'rotation', 'backup_count'], 30)
            )
        )
    
    def _load_market_data_config(self) -> MarketDataConfig:
        """加载市场数据配置"""
        cache_config = self._get_nested(['market_data', 'cache'], {})
        ttl_config = cache_config.get('ttl', {})
        
        return MarketDataConfig(
            default_source=self._get_nested(['market_data', 'default_source'], "ths"),
            cache=CacheConfig(
                enabled=cache_config.get('enabled', True),
                dir=cache_config.get('dir', "data/cache/market_data"),
                max_size=cache_config.get('max_size', 10000),
                persistence=cache_config.get('persistence', True),
                ttl=CacheTTLConfig(
                    realtime_quote=ttl_config.get('realtime_quote', 60),
                    kline_minute=ttl_config.get('kline_minute', 30),
                    kline_day=ttl_config.get('kline_day', 300),
                    kline_week=ttl_config.get('kline_week', 600),
                    kline_month=ttl_config.get('kline_month', 600),
                    basic_info=ttl_config.get('basic_info', 86400),
                    sector_list=ttl_config.get('sector_list', 3600),
                    sector_constituents=ttl_config.get('sector_constituents', 1800),
                    financial_report=ttl_config.get('financial_report', 604800),
                    default=ttl_config.get('default', 300)
                )
            )
        )
    
    def _load_predictor_config(self) -> PredictorConfig:
        """加载预测器配置"""
        return PredictorConfig(
            model_name=self._get_nested(['predictor', 'model_name'], "NeoQuasar/Kronos-small"),
            max_context=self._get_nested(['predictor', 'max_context'], 2048),
            default_pred_len=self._get_nested(['predictor', 'default_pred_len'], 30),
            temperature=self._get_nested(['predictor', 'temperature'], 1.0),
            top_p=self._get_nested(['predictor', 'top_p'], 0.9)
        )
    
    def _load_mobile_control_config(self) -> MobileControlConfig:
        """加载移动控制配置"""
        scrcpy_config = self._get_nested(['mobile_control', 'scrcpy'], {})
        device_config = self._get_nested(['mobile_control', 'device'], {})
        
        return MobileControlConfig(
            scrcpy=ScrcpyConfig(
                max_size=scrcpy_config.get('max_size', 1080),
                max_fps=scrcpy_config.get('max_fps', 25),
                bit_rate=scrcpy_config.get('bit_rate', "2M")
            ),
            device=DeviceConfig(
                serial=device_config.get('serial'),
                connect_timeout=device_config.get('connect_timeout', 10)
            )
        )
    
    def _load_collector_config(self) -> CollectorConfig:
        """加载采集器配置"""
        return CollectorConfig(
            batch_size=self._get_nested(['collector', 'batch_size'], 10),
            delay_between_requests=self._get_nested(['collector', 'delay_between_requests'], 1),
            max_retries=self._get_nested(['collector', 'max_retries'], 3)
        )
    
    def _load_ports_config(self) -> PortsConfig:
        """加载端口配置"""
        return PortsConfig(
            frontend=self._get_nested(['ports', 'frontend'], 3088),
            api=self._get_nested(['ports', 'api'], 8188),
            flower=self._get_nested(['ports', 'flower'], 5556),
            redis=self._get_nested(['ports', 'redis'], 6379)
        )
    
    def _load_llm_config(self) -> LLMConfig:
        """加载大模型配置"""
        import os
        
        # 优先从环境变量读取 API 密钥
        api_key = os.getenv('LLM_API_KEY', '')
        
        if not api_key:
            # 如果环境变量没有，从配置文件读取
            api_key = self._get_nested(['llm', 'api_key'], '')
        
        # 读取 Prompt 配置
        sentiment_prompt = self._get_nested(['llm', 'sentiment_prompt'], '')
        
        return LLMConfig(
            provider=self._get_nested(['llm', 'provider'], 'siliconflow'),
            api_key=api_key,
            model=self._get_nested(['llm', 'model'], 'Qwen/Qwen2.5-7B-Instruct'),
            base_url=self._get_nested(['llm', 'base_url'], ''),
            temperature=self._get_nested(['llm', 'temperature'], 0.1),
            max_tokens=self._get_nested(['llm', 'max_tokens'], 500),
            sentiment_prompt=sentiment_prompt
        )
    
    def _load_mcp_config(self) -> MCPConfig:
        """加载 MCP 配置"""
        enabled = self._get_nested(['mcp', 'enabled'], True)
        servers_config = self._get_nested(['mcp', 'servers'], {})
        
        # 将每个 server 的配置转换为 MCPServerConfig 对象
        servers = {}
        for server_name, server_config in servers_config.items():
            servers[server_name] = MCPServerConfig(
                enabled=server_config.get('enabled', True),
                command=server_config.get('command', ''),
                args=server_config.get('args', []),
                port=server_config.get('port')
            )
        
        return MCPConfig(
            enabled=enabled,
            servers=servers
        )
    
    def _load_notification_config(self) -> NotificationConfig:
        """加载通知配置"""
        wechat = WeChatNotificationConfig(
            enabled=self._get_nested(['notification', 'wechat', 'enabled'], False),
            admin_user_id=self._get_nested(['notification', 'wechat', 'admin_user_id'], ""),
        )
        return NotificationConfig(wechat=wechat)

    def reload(self):
        """重新加载配置"""
        self.__init__()
    
    def get(self, key: str, default=None):
        """
        获取配置值（通用方法）
        
        Args:
            key: 配置键（使用点分隔，如 'logger.level'）
            default: 默认值
            
        Returns:
            配置值
        """
        keys = key.split('.')
        return self._get_nested(keys, default)


# 全局配置实例
global_config = Config()


def get_config() -> Config:
    """获取全局配置实例"""
    return global_config


def reload_config():
    """重新加载配置"""
    global_config.reload()
