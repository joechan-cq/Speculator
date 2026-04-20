"""
SQLAlchemy 数据库管理
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from pathlib import Path
from typing import Optional
from contextlib import contextmanager

from .base import Base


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
            connect_args={'check_same_thread': False}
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
