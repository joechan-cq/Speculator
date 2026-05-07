"""
SQLAlchemy 数据库管理
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from pathlib import Path
from typing import Optional, Dict
from contextlib import contextmanager

from .base import Base


# 全局数据库实例缓存（按 db_path 区分）
_db_instances: Dict[str, 'SQLAlchemyDatabase'] = {}


class SQLAlchemyDatabase:
    """SQLAlchemy 数据库管理类"""
    
    def __init__(self, db_path: str = "data/app.db"):
        """
        初始化数据库
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = Path(db_path)
        # 确保数据库目录存在
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建 SQLite 引擎
        self.engine = create_engine(
            f'sqlite:///{self.db_path}',
            echo=False,
            connect_args={'check_same_thread': False},
            pool_pre_ping=True,  # 连接前 ping 测试，自动回收失效连接
            pool_size=50,  # 连接池大小
            max_overflow=100  # 最大溢出连接数
        )
        
        # 创建会话工厂
        SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )
        
        # 使用 scoped_session 确保线程安全
        self.SessionLocal = scoped_session(SessionLocal)
    
    def get_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()
    
    @contextmanager
    def session_scope(self):
        """
        上下文管理器，自动处理提交、回滚和关闭
        
        Yields:
            Session: 数据库会话
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    def init_tables(self):
        """初始化所有表结构"""
        Base.metadata.create_all(bind=self.engine)
    
    def close(self):
        """关闭数据库连接"""
        self.SessionLocal.remove()
        self.engine.dispose()
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


def get_database(db_path: str = "data/app.db") -> SQLAlchemyDatabase:
    """
    获取数据库实例（单例模式，按 db_path 缓存）
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        SQLAlchemyDatabase: 数据库实例
    """
    global _db_instances
    
    # 规范化路径，确保相同路径使用同一个实例
    normalized_path = str(Path(db_path).resolve())
    
    if normalized_path not in _db_instances:
        _db_instances[normalized_path] = SQLAlchemyDatabase(db_path)
    
    return _db_instances[normalized_path]


def close_database(db_path: Optional[str] = None):
    """
    关闭数据库连接（用于应用关闭时）
    
    Args:
        db_path: 可选，指定关闭哪个数据库连接，不传则关闭所有
    """
    global _db_instances
    
    if db_path:
        normalized_path = str(Path(db_path).resolve())
        if normalized_path in _db_instances:
            _db_instances[normalized_path].close()
            del _db_instances[normalized_path]
    else:
        # 关闭所有数据库连接
        for db in _db_instances.values():
            db.close()
        _db_instances.clear()
