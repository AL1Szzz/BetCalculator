"""
配置文件管理模块
支持多环境配置（开发、测试、生产）
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional


class ConfigManager:
    """配置管理器"""
    
    def __init__(self, env: str = None):
        """
        初始化配置管理器
        
        Args:
            env: 环境类型 ('dev', 'test', 'prod')，默认为从环境变量读取
        """
        self.env = env or os.getenv('APP_ENV', 'dev')
        self.config_dir = Path(__file__).parent
        self.config_data = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        config_files = [
            self.config_dir / 'config.default.json',
            self.config_dir / f'config.{self.env}.json'
        ]
        
        config = {}
        
        for config_file in config_files:
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        file_config = json.load(f)
                        config.update(file_config)
                except (json.JSONDecodeError, IOError) as e:
                    print(f"警告: 无法加载配置文件 {config_file}: {e}")
        
        return config
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值"""
        keys = key.split('.')
        value = self.config_data
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """设置配置值（仅内存中）"""
        keys = key.split('.')
        data = self.config_data
        
        for i, k in enumerate(keys[:-1]):
            if k not in data:
                data[k] = {}
            data = data[k]
        
        data[keys[-1]] = value
    
    def save_to_file(self, filename: Optional[str] = None) -> bool:
        """保存配置到文件"""
        if filename is None:
            filename = f"config.{self.env}.json"
        
        config_file = self.config_dir / filename
        
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config_data, f, indent=2, ensure_ascii=False)
            return True
        except IOError as e:
            print(f"错误: 无法保存配置文件 {config_file}: {e}")
            return False


# 全局配置实例
config = ConfigManager()


def get_config() -> ConfigManager:
    """获取全局配置实例"""
    return config
