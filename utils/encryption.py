"""
历史记录加密模块
使用AES-256-GCM加密算法保护历史记录数据
"""
import os
import base64
import json
import datetime
from typing import Optional, Dict, List, Any, Union
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidTag
import logging

class HistoryEncryptor:
    """历史记录加密器"""
    
    def __init__(self, password: Optional[str] = None) -> None:
        """
        初始化加密器
        
        Args:
            password: 加密密码，如果为None则使用默认密码
        """
        # 使用默认密码或自定义密码
        self.password = password or "SJTt1fiE_History_Encryption_Key_2025"
        
        # 盐值（固定值，确保每次解密一致）
        self.salt = b"bet_calculator_salt_2025"
        
        # 生成密钥
        self.key = self._derive_key()
        
        # 加密算法
        self.aesgcm = AESGCM(self.key)
        
    def _derive_key(self) -> bytes:
        """从密码派生AES-256密钥"""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,  # AES-256需要32字节密钥
            salt=self.salt,
            iterations=100000,  # 高迭代次数增加安全性
        )
        return kdf.derive(self.password.encode('utf-8'))
    
    def encrypt_data(self, data: Dict[str, Any]) -> str:
        """
        加密数据
        
        Args:
            data: 要加密的数据字典
            
        Returns:
            base64编码的加密字符串
        """
        try:
            # 将数据转换为JSON字符串
            json_data = json.dumps(data, ensure_ascii=False)
            
            # 生成随机nonce（12字节，GCM推荐）
            nonce = os.urandom(12)
            
            # 加密数据
            encrypted_data = self.aesgcm.encrypt(nonce, json_data.encode('utf-8'), None)
            
            # 组合nonce和加密数据，然后base64编码
            combined = nonce + encrypted_data
            return base64.b64encode(combined).decode('utf-8')
            
        except Exception as e:
            logging.error(f"加密数据失败: {str(e)}")
            raise
    
    def decrypt_data(self, encrypted_str: str) -> Dict[str, Any]:
        """
        解密数据
        
        Args:
            encrypted_str: base64编码的加密字符串
            
        Returns:
            解密后的数据字典
        """
        try:
            # base64解码
            combined = base64.b64decode(encrypted_str)
            
            # 分离nonce和加密数据
            nonce = combined[:12]
            encrypted_data = combined[12:]
            
            # 解密数据
            decrypted_bytes = self.aesgcm.decrypt(nonce, encrypted_data, None)
            
            # 转换为JSON并返回字典
            json_data = decrypted_bytes.decode('utf-8')
            return json.loads(json_data)
            
        except InvalidTag:
            logging.error("解密失败：无效的认证标签（密码错误或数据损坏）")
            raise
        except Exception as e:
            logging.error(f"解密数据失败: {str(e)}")
            raise
    
    def encrypt_history_list(self, history_list: List[Dict[str, Any]]) -> str:
        """
        加密历史记录列表
        
        Args:
            history_list: 历史记录列表
            
        Returns:
            加密后的字符串
        """
        data: Dict[str, Any] = {
            "version": "1.0",
            "timestamp": "2025-12-21",
            "history": history_list
        }
        return self.encrypt_data(data)
    
    def decrypt_history_list(self, encrypted_str: str) -> List[Dict[str, Any]]:
        """
        解密历史记录列表
        
        Args:
            encrypted_str: 加密的历史记录字符串
            
        Returns:
            历史记录列表
        """
        data: Dict[str, Any] = self.decrypt_data(encrypted_str)
        return data.get("history", [])


class HistoryManager:
    """历史记录管理器（整合加密功能）"""
    
    def __init__(self, password: Optional[str] = None) -> None:
        """
        初始化历史记录管理器
        
        Args:
            password: 加密密码，如果为None则使用默认密码
        """
        self.encryptor = HistoryEncryptor(password)
        self.history_file = "bet_history.dat"
        self.max_records = 100  # 最大记录数
        
    def load_history(self) -> List[Dict[str, Any]]:
        """
        加载历史记录
        
        Returns:
            历史记录列表
        """
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, "r", encoding="utf-8") as f:
                    encrypted_str = f.read().strip()
                    
                if encrypted_str:
                    return self.encryptor.decrypt_history_list(encrypted_str)
        except Exception as e:
            logging.error(f"加载历史记录失败: {str(e)}")
            # 如果解密失败，尝试加载旧的pickle格式（向后兼容）
            try:
                import pickle
                with open(self.history_file, "rb") as f:
                    return pickle.load(f)
            except:
                pass
                
        return []
    
    def save_history(self, record: Dict[str, Any]) -> bool:
        """
        保存历史记录
        
        Args:
            record: 要保存的记录字典
            
        Returns:
            保存是否成功
        """
        try:
            # 添加时间戳
            record['timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 加载现有历史记录
            history: List[Dict[str, Any]] = self.load_history()
            
            # 添加新记录
            history.append(record)
            
            # 限制记录数量
            if len(history) > self.max_records:
                history = history[-self.max_records:]
            
            # 加密并保存
            encrypted_str = self.encryptor.encrypt_history_list(history)
            
            with open(self.history_file, "w", encoding="utf-8") as f:
                f.write(encrypted_str)
                
            return True
            
        except Exception as e:
            logging.error(f"保存历史记录失败: {str(e)}")
            return False
    
    def export_to_excel(self, filename: str = "bet_history_export.xlsx") -> bool:
        """
        导出历史记录到Excel
        
        Args:
            filename: 导出文件名
            
        Returns:
            导出是否成功
        """
        try:
            import pandas as pd
            
            history = self.load_history()
            if not history:
                return False
                
            # 转换为DataFrame
            df = pd.DataFrame(history)
            
            # 保存到Excel
            df.to_excel(filename, index=False)
            return True
            
        except ImportError:
            logging.error("导出失败：请先安装pandas库 (pip install pandas)")
            return False
        except Exception as e:
            logging.error(f"导出历史记录失败: {str(e)}")
            return False
    
    def export_to_csv(self, filename: str = "bet_history_export.csv") -> bool:
        """
        导出历史记录到CSV
        
        Args:
            filename: 导出文件名
            
        Returns:
            导出是否成功
        """
        try:
            import pandas as pd
            
            history = self.load_history()
            if not history:
                return False
                
            # 转换为DataFrame
            df = pd.DataFrame(history)
            
            # 保存到CSV
            df.to_csv(filename, index=False, encoding='utf-8-sig')
            return True
            
        except ImportError:
            logging.error("导出失败：请先安装pandas库 (pip install pandas)")
            return False
        except Exception as e:
            logging.error(f"导出历史记录失败: {str(e)}")
            return False
    
    def clear_history(self) -> bool:
        """
        清空历史记录
        
        Returns:
            清空是否成功
        """
        try:
            if os.path.exists(self.history_file):
                os.remove(self.history_file)
            return True
        except Exception as e:
            logging.error(f"清空历史记录失败: {str(e)}")
            return False
    
    def get_history_stats(self) -> Dict[str, Union[int, float]]:
        """
        获取历史记录统计信息
        
        Returns:
            统计信息字典
        """
        history: List[Dict[str, Any]] = self.load_history()
        
        if not history:
            return {
                "total_records": 0,
                "total_profit": 0,
                "avg_profit": 0,
                "win_rate": 0
            }
        
        # 计算总利润
        total_profit: float = 0.0
        win_count: int = 0
        
        for record in history:
            if 'profit' in record:
                profit = record['profit']
                if isinstance(profit, (int, float)):
                    total_profit += float(profit)
                    if profit > 0:
                        win_count += 1
        
        return {
            "total_records": len(history),
            "total_profit": round(total_profit, 2),
            "avg_profit": round(total_profit / len(history), 2) if history else 0,
            "win_rate": round(win_count / len(history) * 100, 2) if history else 0
        }


# 全局历史记录管理器实例
_history_manager = None

def get_history_manager(password: Optional[str] = None) -> HistoryManager:
    """
    获取历史记录管理器单例
    
    Args:
        password: 加密密码
        
    Returns:
        HistoryManager实例
    """
    global _history_manager
    if _history_manager is None:
        _history_manager = HistoryManager(password)
    return _history_manager


def migrate_old_history() -> bool:
    """
    迁移旧的pickle格式历史记录到加密格式
    
    Returns:
        迁移是否成功
    """
    try:
        old_file = "bet_history.dat"
        
        if not os.path.exists(old_file):
            return True  # 没有旧文件，无需迁移
            
        # 尝试读取旧格式
        import pickle
        with open(old_file, "rb") as f:
            old_history = pickle.load(f)
        
        if not old_history:
            return True  # 空历史记录，无需迁移
            
        # 使用新的加密格式保存
        manager = get_history_manager()
        
        # 备份旧文件
        import shutil
        shutil.copy2(old_file, f"{old_file}.backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}")
        
        # 保存为新格式
        encrypted_str = manager.encryptor.encrypt_history_list(old_history)
        with open(old_file, "w", encoding="utf-8") as f:
            f.write(encrypted_str)
            
        logging.info(f"成功迁移 {len(old_history)} 条历史记录到加密格式")
        return True
        
    except Exception as e:
        logging.error(f"迁移历史记录失败: {str(e)}")
        return False


if __name__ == "__main__":
    # 测试加密功能
    test_data: List[Dict[str, Any]] = [
        {
            "type": "套利",
            "profit": 150.5,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        },
        {
            "type": "凯利",
            "profit": 89.3,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    ]
    
    encryptor = HistoryEncryptor()
    encrypted = encryptor.encrypt_history_list(test_data)
    print(f"加密后的数据长度: {len(encrypted)} 字符")
    
    decrypted = encryptor.decrypt_history_list(encrypted)
    print(f"解密后的数据: {decrypted}")
    
    # 测试管理器
    manager = HistoryManager()
    print(f"测试保存: {manager.save_history(test_data[0])}")
    print(f"测试加载: {len(manager.load_history())} 条记录")
