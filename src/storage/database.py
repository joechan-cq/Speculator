"""
通用数据库连接管理
"""
import sqlite3
from pathlib import Path
from typing import Optional, Union
from src.monitor import get_storage_logger

# 获取日志记录器
logger = get_storage_logger()


class Database:
    """数据库连接管理类"""
    
    def __init__(self, db_path: str = "data/speculator.db"):
        """
        初始化数据库
        
        Args:
            db_path: 数据库文件路径
        """
        logger.debug(f"初始化 Database，路径：{db_path}")
        self.db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None
    
    def connect(self) -> sqlite3.Connection:
        """
        创建数据库连接
        
        Returns:
            sqlite3.Connection: 数据库连接对象
        """
        # 确保数据库目录存在
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建连接
        logger.debug(f"创建数据库连接：{self.db_path}")
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row  # 返回字典格式结果
        logger.debug(f"数据库连接成功：{self.db_path}")
        return self._conn
    
    def get_connection(self) -> Optional[sqlite3.Connection]:
        """获取当前连接"""
        if self._conn is None:
            return self.connect()
        return self._conn
    
    def close(self):
        """关闭数据库连接"""
        if self._conn:
            logger.debug(f"关闭数据库连接：{self.db_path}")
            self._conn.close()
            self._conn = None
            logger.debug("数据库连接已关闭")
    
    def init_schema(self, schema_sql: str):
        """
        初始化数据库表结构
        
        Args:
            schema_sql: SQL 建表语句
        """
        if self._conn is None:
            self.connect()
        
        assert self._conn is not None  # 确保连接已创建
        logger.debug("开始初始化表结构")
        cursor = self._conn.cursor()
        cursor.executescript(schema_sql)
        self._conn.commit()
        logger.debug("数据库表结构初始化完成")
    
    def execute(self, sql: str, params: Optional[Union[tuple, dict]] = None):
        """
        执行 SQL 语句
        
        Args:
            sql: SQL 语句
            params: 参数元组或字典
            
        Returns:
            cursor: 游标对象
        """
        if self._conn is None:
            self.connect()
        
        assert self._conn is not None  # 确保连接已创建
        cursor = self._conn.cursor()
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        self._conn.commit()
        return cursor
    
    def fetchall(self, sql: str, params: Optional[tuple] = None):
        """
        查询所有结果
        
        Args:
            sql: SQL 语句
            params: 参数元组
            
        Returns:
            list: 查询结果列表
        """
        cursor = self.execute(sql, params)
        return cursor.fetchall()
    
    def fetchone(self, sql: str, params: Optional[tuple] = None):
        """
        查询单条结果
        
        Args:
            sql: SQL 语句
            params: 参数元组
            
        Returns:
            dict: 查询结果
        """
        cursor = self.execute(sql, params)
        return cursor.fetchone()
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()
