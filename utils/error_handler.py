"""
统一错误处理机制
提供结构化的错误处理、异常捕获和错误报告功能
"""

import logging
import traceback
import sys
import datetime
from typing import Any, Callable, Optional, Type, TypeVar
from functools import wraps

T = TypeVar('T')


class AppError(Exception):
    """应用程序基础异常类"""
    
    def __init__(self, message: str, code: int = 500, details: Optional[dict] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}
        self.timestamp = datetime.datetime.now()
    
    def to_dict(self) -> dict:
        """将异常转换为字典格式"""
        return {
            'error': self.__class__.__name__,
            'message': self.message,
            'code': self.code,
            'details': self.details,
            'timestamp': self.timestamp.isoformat()
        }
    
    def __str__(self) -> str:
        return f"{self.__class__.__name__}(code={self.code}): {self.message}"


class ValidationError(AppError):
    """数据验证错误"""
    def __init__(self, message: str, field: Optional[str] = None):
        details = {'field': field} if field else {}
        super().__init__(message, code=400, details=details)


class CalculationError(AppError):
    """计算错误"""
    def __init__(self, message: str, calculation_type: Optional[str] = None):
        details = {'calculation_type': calculation_type} if calculation_type else {}
        super().__init__(message, code=422, details=details)


class AuthError(AppError):
    """认证错误"""
    def __init__(self, message: str):
        super().__init__(message, code=401)


class DatabaseError(AppError):
    """数据库错误"""
    def __init__(self, message: str, operation: Optional[str] = None):
        details = {'operation': operation} if operation else {}
        super().__init__(message, code=503, details=details)


class ErrorHandler:
    """错误处理器"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
    
    def handle_exception(self, exc: Exception, context: Optional[str] = None) -> dict:
        """
        处理异常并返回错误信息
        
        Args:
            exc: 异常对象
            context: 上下文信息
            
        Returns:
            错误信息字典
        """
        error_info = {
            'type': exc.__class__.__name__,
            'message': str(exc),
            'context': context,
            'traceback': traceback.format_exc()
        }
        
        # 记录错误
        self.logger.error(f"错误发生: {context or '未知上下文'}", exc_info=exc)
        
        # 如果是AppError，使用其格式
        if isinstance(exc, AppError):
            error_info.update(exc.to_dict())
        
        return error_info
    
    def safe_execute(self, func: Callable[..., T], *args, **kwargs) -> tuple[Optional[T], Optional[dict]]:
        """
        安全执行函数，捕获所有异常
        
        Args:
            func: 要执行的函数
            *args: 函数参数
            **kwargs: 函数关键字参数
            
        Returns:
            (结果, 错误信息) 元组
        """
        try:
            result = func(*args, **kwargs)
            return result, None
        except Exception as exc:
            error_info = self.handle_exception(exc, f"执行函数 {func.__name__}")
            return None, error_info
    
    def show_error_dialog(self, error_info: dict, parent=None):
        """
        显示错误对话框（GUI）
        
        Args:
            error_info: 错误信息字典
            parent: 父窗口
        """
        try:
            import tkinter as tk
            from tkinter import messagebox
            
            error_type = error_info.get('type', '未知错误')
            error_msg = error_info.get('message', '发生未知错误')
            
            # 简化的错误消息
            simple_msg = f"{error_type}: {error_msg}"
            
            if parent and hasattr(parent, 'tk'):
                messagebox.showerror("错误", simple_msg, parent=parent)
            else:
                messagebox.showerror("错误", simple_msg)
                
        except ImportError:
            # 如果没有tkinter，打印到控制台
            print(f"错误: {error_info}")
        except Exception as e:
            self.logger.error(f"显示错误对话框失败: {e}")


def error_handler(logger: Optional[logging.Logger] = None):
    """
    错误处理装饰器
    
    Args:
        logger: 日志记录器
        
    Returns:
        装饰器函数
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            handler = ErrorHandler(logger)
            result, error = handler.safe_execute(func, *args, **kwargs)
            if error is not None:
                # 如果发生错误，返回None（或者根据函数返回类型返回适当的值）
                # 对于返回None的函数，直接返回None
                if func.__annotations__.get('return') is None or func.__annotations__.get('return') == type(None):
                    return None
                # 对于其他返回类型，尝试返回适当的默认值
                return_type = func.__annotations__.get('return')
                if return_type == bool:
                    return False
                elif return_type == int:
                    return 0
                elif return_type == float:
                    return 0.0
                elif return_type == str:
                    return ""
                elif return_type == list:
                    return []
                elif return_type == dict:
                    return {}
                else:
                    return None
            return result
        return wrapper
    return decorator


def validate_input(value: Any, field_name: str, validators: list[Callable[[Any], bool]], 
                  error_message: Optional[str] = None) -> None:
    """
    验证输入值
    
    Args:
        value: 要验证的值
        field_name: 字段名
        validators: 验证器函数列表
        error_message: 自定义错误消息
        
    Raises:
        ValidationError: 验证失败时抛出
    """
    for validator in validators:
        if not validator(value):
            msg = error_message or f"字段 '{field_name}' 验证失败"
            raise ValidationError(msg, field=field_name)


# 常用验证器
def is_positive(value: Any) -> bool:
    """检查是否为正数"""
    try:
        return float(value) > 0
    except (ValueError, TypeError):
        return False


def is_percentage(value: Any) -> bool:
    """检查是否为百分比（0-100）"""
    try:
        num = float(value)
        return 0 <= num <= 100
    except (ValueError, TypeError):
        return False


def is_odds(value: Any) -> bool:
    """检查是否为有效赔率（大于1）"""
    try:
        return float(value) > 1
    except (ValueError, TypeError):
        return False


# 全局错误处理器实例
error_handler_instance = ErrorHandler()
