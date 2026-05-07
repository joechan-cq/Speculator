"""
系统配置管理服务
管理系统配置，支持动态加载和保存
"""
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from datetime import datetime
from src.monitor.logger import get_services_logger
from config import get_config

logger = get_services_logger()
config = get_config()


class ConfigService:
    """配置管理服务"""
    
    def __init__(self, config_path: str = None):
        """
        初始化配置服务
        
        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            # 默认使用 config/config.yaml
            self.config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        else:
            self.config_path = Path(config_path)
        
        # 确保配置文件存在
        if not self.config_path.exists():
            logger.warning(f"配置文件不存在：{self.config_path}")
    
    def get_config(self, key: str = None) -> Any:
        """
        获取配置值
        
        Args:
            key: 配置键（使用点分隔，如 'llm.provider'）
            
        Returns:
            配置值
        """
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            if key is None:
                return config
            
            # 解析嵌套键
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
        更新配置值
        
        Args:
            key: 配置键（使用点分隔，如 'llm.api_key'）
            value: 新值
            save: 是否立即保存到文件
            
        Returns:
            bool: 是否成功
        """
        try:
            # 读取配置
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 解析嵌套键并更新
            keys = key.split('.')
            current = config
            
            # 遍历到倒数第二层
            for k in keys[:-1]:
                if k not in current:
                    current[k] = {}
                current = current[k]
            
            # 设置值
            current[keys[-1]] = value
            
            # 保存配置
            if save:
                self._save_config(config)
            
            logger.info(f"配置已更新：{key} = {value}")
            return True
            
        except Exception as e:
            logger.error(f"更新配置失败：{e}")
            return False
    
    def update_batch(self, updates: Dict[str, Any], save: bool = True) -> bool:
        """
        批量更新配置
        
        Args:
            updates: 更新字典 {key: value}
            save: 是否立即保存
            
        Returns:
            bool: 是否成功
        """
        try:
            # 读取配置
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 批量更新
            for key, value in updates.items():
                keys = key.split('.')
                current = config
                
                # 遍历到倒数第二层
                for k in keys[:-1]:
                    if k not in current:
                        current[k] = {}
                    current = current[k]
                
                # 设置值
                current[keys[-1]] = value
            
            # 保存配置
            if save:
                self._save_config(config)
            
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
    
    def get_agent_llm_config(self) -> Dict[str, Any]:
        """获取 AI Agent 大模型配置"""
        config = self.get_config('agent_llm')
        if config is None:
            config = {}
        
        # 返回完整配置（包括默认值）
        return {
            'api_key': config.get('api_key', ''),
            'model': config.get('model', 'gpt-3.5-turbo'),
            'base_url': config.get('base_url', 'https://api.openai.com/v1'),
            'temperature': config.get('temperature', 0.7),
            'max_tokens': config.get('max_tokens', 2000),
        }
    
    def update_agent_llm_config(self, agent_llm_config: Dict[str, Any]) -> bool:
        """
        更新 AI Agent 大模型配置
        
        Args:
            agent_llm_config: Agent LLM 配置字典
            
        Returns:
            bool: 是否成功
        """
        updates = {}
        
        # 构建批量更新
        for key, value in agent_llm_config.items():
            if value is not None:  # 只更新非 None 值
                updates[f'agent_llm.{key}'] = value
        
        return self.update_batch(updates, save=True)


# 全局实例
config_service = ConfigService()


def get_config_service() -> ConfigService:
    """获取配置服务实例"""
    return config_service
