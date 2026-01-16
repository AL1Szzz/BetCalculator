"""
结构化日志系统
提供JSON格式的日志记录，便于日志分析和排查
"""

import logging
import logging.handlers
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, Optional
import traceback

from config.settings import get_config


class JSONFormatter(logging.Formatter):
    """JSON格式的日志格式化器"""
    
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录为JSON字符串"""
        log_data = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
            'thread': record.threadName,
            'process': record.processName,
        }
        
        # 添加异常信息
        if record.exc_info:
            log_data['exception'] = {
                'type': record.exc_info[0].__name__ if record.exc_info[0] else None,
                'message': str(record.exc_info[1]) if record.exc_info[1] else None,
                'traceback': self.formatException(record.exc_info)
            }
        
        # 添加额外字段
        if hasattr(record, 'extra_fields') and record.extra_fields:
            log_data.update(record.extra_fields)
        
        return json.dumps(log_data, ensure_ascii=False)
    
    def formatException(self, exc_info) -> str:
        """格式化异常信息"""
        return ''.join(traceback.format_exception(*exc_info))


class StructuredLogger:
    """结构化日志记录器"""
    
    def __init__(self, name: str = None):
        """
        初始化结构化日志记录器
        
        Args:
            name: 日志记录器名称
        """
        self.config = get_config()
        self.name = name or __name__
        self.logger = logging.getLogger(self.name)
        self._setup_logger()
    
    def _setup_logger(self) -> None:
        """设置日志记录器"""
        # 清除现有处理器
        self.logger.handlers.clear()
        
        # 设置日志级别
        log_level = self.config.get('logging.level', 'INFO')
        self.logger.setLevel(getattr(logging, log_level.upper()))
        
        # 创建日志目录
        log_dir = Path(self.config.get('paths.logs_dir', 'logs'))
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 文件处理器（JSON格式）
        log_file = log_dir / self.config.get('logging.file', 'app.log')
        max_size = self.config.get('logging.max_file_size', 10 * 1024 * 1024)  # 10MB
        backup_count = self.config.get('logging.backup_count', 5)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setFormatter(JSONFormatter())
        
        # 控制台处理器（简单格式）
        console_handler = logging.StreamHandler()
        console_format = self.config.get('logging.format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        console_handler.setFormatter(logging.Formatter(console_format))
        
        # 添加处理器
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
    
    def log_with_context(self, level: str, message: str, **kwargs) -> None:
        """
        记录带上下文的日志
        
        Args:
            level: 日志级别
            message: 日志消息
            **kwargs: 额外上下文字段
        """
        log_method = getattr(self.logger, level.lower())
        
        # 创建带额外字段的日志记录
        extra = {'extra_fields': kwargs}
        log_method(message, extra=extra)
    
    def info(self, message: str, **kwargs) -> None:
        """记录INFO级别日志"""
        self.log_with_context('info', message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> None:
        """记录WARNING级别日志"""
        self.log_with_context('warning', message, **kwargs)
    
    def error(self, message: str, **kwargs) -> None:
        """记录ERROR级别日志"""
        self.log_with_context('error', message, **kwargs)
    
    def debug(self, message: str, **kwargs) -> None:
        """记录DEBUG级别日志"""
        self.log_with_context('debug', message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> None:
        """记录CRITICAL级别日志"""
        self.log_with_context('critical', message, **kwargs)
    
    def exception(self, message: str, exc: Exception = None, **kwargs) -> None:
        """
        记录异常日志
        
        Args:
            message: 日志消息
            exc: 异常对象
            **kwargs: 额外上下文字段
        """
        if exc:
            kwargs['exception_type'] = exc.__class__.__name__
            kwargs['exception_message'] = str(exc)
        
        self.logger.exception(message, extra={'extra_fields': kwargs})
    
    def log_calculation(self, calculation_type: str, params: Dict[str, Any], 
                       result: Dict[str, Any], **kwargs) -> None:
        """
        记录计算日志
        
        Args:
            calculation_type: 计算类型（套利、凯利等）
            params: 计算参数
            result: 计算结果
            **kwargs: 额外上下文字段
        """
        log_data = {
            'calculation_type': calculation_type,
            'params': params,
            'result': result,
            **kwargs
        }
        self.info(f"计算完成: {calculation_type}", **log_data)
    
    def log_user_action(self, action: str, user_id: str = None, **kwargs) -> None:
        """
        记录用户操作日志
        
        Args:
            action: 用户操作
            user_id: 用户ID
            **kwargs: 额外上下文字段
        """
        log_data = {
            'action': action,
            'user_id': user_id,
            **kwargs
        }
        self.info(f"用户操作: {action}", **log_data)


# 全局日志记录器实例
def get_logger(name: str = None) -> StructuredLogger:
    """
    获取日志记录器实例
    
    Args:
        name: 日志记录器名称
        
    Returns:
        结构化日志记录器实例
    """
    return StructuredLogger(name)


# 默认应用日志记录器
app_logger = get_logger('bet_calculator')
