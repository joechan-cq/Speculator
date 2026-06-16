"""
系统配置管理服务
管理系统配置，支持动态加载和保存
"""
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from src.monitor.logger import get_services_logger
from config import get_config

logger = get_services_logger()
config = get_config()


class ConfigService:
    """配置管理服务"""
    
    # 读写路由到 llm.yaml 的配置节
    _LLM_SECTIONS = ('llm', 'stock_analyst_llm', 'daily_report_llm', 'trading_agent_llm', 'android_agent_llm')

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置服务

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            self.config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        else:
            self.config_path = Path(config_path)

        self.llm_config_path = self.config_path.parent / "llm.yaml"

        if not self.config_path.exists():
            logger.warning(f"配置文件不存在：{self.config_path}")
    
    def _load_yaml(self, path: Path) -> Dict[str, Any]:
        """安全加载 YAML 文件，不存在时返回空字典"""
        try:
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
        except Exception as e:
            logger.error(f"读取配置失败 {path}：{e}")
        return {}

    def get_config(self, key: Optional[str] = None) -> Any:
        """
        获取配置值。llm / agent_llm 节从 llm.yaml 读取，其余从 config.yaml 读取。

        Args:
            key: 配置键（使用点分隔，如 'llm.api_key'）

        Returns:
            配置值
        """
        try:
            config = self._load_yaml(self.config_path)

            # 合并 llm.yaml 中的敏感节
            llm_data = self._load_yaml(self.llm_config_path)
            for section in self._LLM_SECTIONS:
                if section in llm_data:
                    config[section] = llm_data[section]

            if key is None:
                return config

            keys = key.split('.')
            value = config
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return None
            return value

        except Exception as e:
            logger.error(f"读取配置失败：{e}")
            return None
    
    def update_config(self, key: str, value: Any, save: bool = True) -> bool:
        """
        更新单个配置值。llm.* / agent_llm.* 写入 llm.yaml，其余写入 config.yaml。
        """
        return self.update_batch({key: value}, save)

    def update_batch(self, updates: Dict[str, Any], save: bool = True) -> bool:
        """
        批量更新配置。llm.* / agent_llm.* 写入 llm.yaml，其余写入 config.yaml。
        """
        try:
            def _is_llm_key(k: str) -> bool:
                return any(k == s or k.startswith(s + '.') for s in self._LLM_SECTIONS)

            main_updates = {k: v for k, v in updates.items() if not _is_llm_key(k)}
            llm_updates = {k: v for k, v in updates.items() if _is_llm_key(k)}

            def _apply(config: Dict, key: str, value: Any) -> None:
                keys = key.split('.')
                cur = config
                for k in keys[:-1]:
                    cur = cur.setdefault(k, {})
                cur[keys[-1]] = value

            if main_updates:
                config = self._load_yaml(self.config_path)
                for key, value in main_updates.items():
                    _apply(config, key, value)
                if save:
                    self._save_config(config)

            if llm_updates:
                llm_config = self._load_yaml(self.llm_config_path)
                for key, value in llm_updates.items():
                    _apply(llm_config, key, value)
                if save:
                    self._save_llm_config(llm_config)

            logger.info(f"批量配置已更新：{len(updates)} 项")
            return True

        except Exception as e:
            logger.error(f"批量更新配置失败：{e}")
            return False
    
    def _save_config(self, config: Dict[str, Any]):
        """
        保存配置到文件
        
        Args:
            config: 配置字典
        """
        # 备份原配置
        backup_path = self.config_path.with_suffix('.yaml.bak')
        try:
            if self.config_path.exists():
                import shutil
                shutil.copy2(self.config_path, backup_path)
        except Exception as e:
            logger.warning(f"备份配置失败：{e}")
        
        # 保存新配置
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(
                config, 
                f, 
                allow_unicode=True, 
                default_flow_style=False,
                sort_keys=False
            )
        
        logger.info(f"配置已保存到：{self.config_path}")

    def _save_llm_config(self, config: Dict[str, Any]) -> None:
        """保存 LLM 敏感配置到 llm.yaml"""
        with open(self.llm_config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        logger.info(f"LLM 配置已保存到：{self.llm_config_path}")

    def get_llm_config(self) -> Dict[str, Any]:
        """获取大模型配置（情绪分析）"""
        config = self.get_config('llm')
        if config is None:
            config = {}
        
        # 返回完整配置（包括默认值）
        return {
            'api_key': config.get('api_key', ''),
            'model': config.get('model', ''),
            'base_url': config.get('base_url', ''),
            'temperature': config.get('temperature', 0.1),
            'max_tokens': config.get('max_tokens', 500),
            'sentiment_prompt': config.get('sentiment_prompt', ''),
        }
    
    def update_llm_config(self, llm_config: Dict[str, Any]) -> bool:
        """
        更新大模型配置（情绪分析）
        
        Args:
            llm_config: LLM 配置字典
            
        Returns:
            bool: 是否成功
        """
        updates = {}
        
        # 构建批量更新
        for key, value in llm_config.items():
            if value is not None:  # 只更新非 None 值
                updates[f'llm.{key}'] = value
        
        return self.update_batch(updates, save=True)
    
    def _get_named_llm_config(self, section: str) -> Dict[str, Any]:
        """读取指定节的 LLM 配置，附带默认值"""
        config = self.get_config(section) or {}
        return {
            'api_key': config.get('api_key', ''),
            'model': config.get('model', 'gpt-3.5-turbo'),
            'base_url': config.get('base_url', 'https://api.openai.com/v1'),
            'temperature': config.get('temperature', 0.7),
            'max_tokens': config.get('max_tokens', 2000),
            'timeout': config.get('timeout', 300),
        }

    def _update_named_llm_config(self, section: str, llm_config: Dict[str, Any]) -> bool:
        """写入指定节的 LLM 配置"""
        updates = {f'{section}.{k}': v for k, v in llm_config.items() if v is not None}
        return self.update_batch(updates, save=True)

    def get_stock_analyst_llm_config(self) -> Dict[str, Any]:
        """个股深度分析 Agent 的 LLM 配置"""
        return self._get_named_llm_config('stock_analyst_llm')

    def get_daily_report_llm_config(self) -> Dict[str, Any]:
        """日报生成 Agent 的 LLM 配置"""
        return self._get_named_llm_config('daily_report_llm')

    def get_trading_agent_llm_config(self) -> Dict[str, Any]:
        """自动化交易 Agent 的 LLM 配置"""
        return self._get_named_llm_config('trading_agent_llm')

    def update_stock_analyst_llm_config(self, cfg: Dict[str, Any]) -> bool:
        return self._update_named_llm_config('stock_analyst_llm', cfg)

    def update_daily_report_llm_config(self, cfg: Dict[str, Any]) -> bool:
        return self._update_named_llm_config('daily_report_llm', cfg)

    def update_trading_agent_llm_config(self, cfg: Dict[str, Any]) -> bool:
        return self._update_named_llm_config('trading_agent_llm', cfg)

    def get_android_agent_llm_config(self) -> Dict[str, Any]:
        """Android 子 Agent (Flash 模型) 的 LLM 配置"""
        return self._get_named_llm_config('android_agent_llm')

    def update_android_agent_llm_config(self, cfg: Dict[str, Any]) -> bool:
        return self._update_named_llm_config('android_agent_llm', cfg)

    def get_agent_llm_config(self) -> Dict[str, Any]:
        """兼容旧代码：返回 stock_analyst_llm 配置"""
        return self.get_stock_analyst_llm_config()

    def update_agent_llm_config(self, agent_llm_config: Dict[str, Any]) -> bool:
        """兼容旧代码：更新 stock_analyst_llm 配置"""
        return self.update_stock_analyst_llm_config(agent_llm_config)


# 全局实例
config_service = ConfigService()


def get_config_service() -> ConfigService:
    """获取配置服务实例"""
    return config_service
