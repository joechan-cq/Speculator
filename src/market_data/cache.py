"""
Market Data Cache Layer
数据缓存管理模块
"""

from functools import wraps
from typing import Any, Optional, Callable
import hashlib
import json
import time
from pathlib import Path
import threading
from datetime import datetime
import pandas as pd


class CustomJSONEncoder(json.JSONEncoder):
    """自定义 JSON 编码器"""
    
    def default(self, o):
        if isinstance(o, datetime):
            return {'__type__': 'datetime', 'value': o.isoformat()}
        elif isinstance(o, pd.DataFrame):
            return {'__type__': 'DataFrame', 'data': o.to_dict(), 'columns': o.columns.tolist()}
        elif isinstance(o, pd.Timestamp):
            return {'__type__': 'Timestamp', 'value': o.isoformat()}
        elif hasattr(o, 'isoformat'):
            return {'__type__': o.__class__.__name__, 'value': o.isoformat()}
        elif hasattr(o, '__dict__'):
            return {'__type__': o.__class__.__name__, 'data': o.__dict__}
        return super().default(o)


def custom_json_decoder(d):
    """自定义 JSON 解码器"""
    if '__type__' in d:
        if d['__type__'] == 'datetime':
            return datetime.fromisoformat(d['value'])
        elif d['__type__'] == 'Timestamp':
            return pd.Timestamp(d['value'])
        elif d['__type__'] == 'date':
            return datetime.fromisoformat(d['value']).date()
        elif d['__type__'] == 'DataFrame':
            df = pd.DataFrame(d['data'])
            if 'columns' in d:
                df = df[d['columns']]
            return df
        elif d['__type__'] == 'Quote':
            from .models import Quote
            quote = Quote(**d['data'])
            return quote
        elif d['__type__'] == 'StockInfo':
            from .models import StockInfo
            info = StockInfo(**d['data'])
            return info
    return d


class CacheConfig:
    """缓存配置"""
    
    # 默认缓存时长（秒）
    DEFAULT_TTL = {
        'realtime_quote': 60,
        'kline_minute': 30,
        'kline_day': 300,
        'kline_week': 600,
        'kline_month': 600,
        'basic_info': 86400,
        'sector_list': 3600,
        'sector_constituents': 1800,
        'financial_report': 604800,
        'default': 300,
    }
    
    CACHE_DIR = Path(__file__).parent / ".cache"
    ENABLE_PERSISTENCE = True
    MAX_CACHE_SIZE = 10000


class CacheEntry:
    """缓存条目"""
    
    def __init__(self, data: Any, ttl: int):
        self.data = data
        self.created_at = time.time()
        self.ttl = ttl
    
    def is_expired(self) -> bool:
        """是否过期"""
        return time.time() - self.created_at > self.ttl
    
    def remaining_time(self) -> float:
        """剩余时间（秒）"""
        return max(0, self.ttl - (time.time() - self.created_at))


class DataCache:
    """数据缓存管理器"""
    
    def __init__(self, config: Optional[CacheConfig] = None):
        self.config = config or CacheConfig()
        self._cache: dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._stats = {
            'hits': 0,
            'misses': 0,
            'writes': 0,
        }
        
        if self.config.ENABLE_PERSISTENCE:
            self.config.CACHE_DIR.mkdir(exist_ok=True)
            self._load_from_disk()
    
    def _generate_key(self, func_name: str, *args, **kwargs) -> str:
        """生成缓存键"""
        key_data = json.dumps({
            'func': func_name,
            'args': args,
            'kwargs': kwargs,
        }, default=str, sort_keys=True)
        
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        key = self._safe_filename(key)
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                self._stats['misses'] += 1
                return None
            
            if entry.is_expired():
                del self._cache[key]
                self._stats['misses'] += 1
                return None
            
            self._stats['hits'] += 1
            return entry.data
    
    def set(self, key: str, data: Any, ttl: int):
        """设置缓存"""
        key = self._safe_filename(key)
        with self._lock:
            if len(self._cache) >= self.config.MAX_CACHE_SIZE:
                self._cleanup_oldest(100)
            
            entry = CacheEntry(data, ttl)
            self._cache[key] = entry
            self._stats['writes'] += 1
            
            if self.config.ENABLE_PERSISTENCE:
                self._save_to_disk(key, entry)
    
    def delete(self, key: str):
        """删除缓存"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
    
    def clear(self):
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            if self.config.ENABLE_PERSISTENCE:
                for cache_file in self.config.CACHE_DIR.glob("*.json"):
                    cache_file.unlink()
    
    def _cleanup_oldest(self, count: int):
        """清理最旧的缓存条目"""
        sorted_entries = sorted(
            self._cache.items(),
            key=lambda x: x[1].created_at
        )
        
        for key, _ in sorted_entries[:count]:
            del self._cache[key]
    
    @staticmethod
    def _safe_filename(key: str) -> str:
        """将 cache key 转为 Windows 安全的文件名（替换不合法字符）"""
        return key.replace(':', '_').replace('/', '_').replace('\\', '_').replace('*', '_').replace('?', '_').replace('"', '_').replace('<', '_').replace('>', '_').replace('|', '_')

    def _save_to_disk(self, key: str, entry: CacheEntry):
        """持久化到磁盘"""
        try:
            cache_file = self.config.CACHE_DIR / f"{self._safe_filename(key)}.json"
            data = {
                'data': entry.data,
                'created_at': entry.created_at,
                'ttl': entry.ttl,
            }
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, cls=CustomJSONEncoder)
        except Exception as e:
            print(f"缓存持久化失败：{e}")
    
    def _load_from_disk(self):
        """从磁盘加载缓存"""
        try:
            if not self.config.CACHE_DIR.exists():
                return
            
            for cache_file in self.config.CACHE_DIR.glob("*.json"):
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        data = json.load(f, object_hook=custom_json_decoder)

                    # 文件名中 _ 可能是原始 key 里的 :，也可能本来就是 _
                    # 直接用文件名作 key（存取都用安全 key）
                    key = cache_file.stem
                    entry = CacheEntry(
                        data=data['data'],
                        ttl=data['ttl']
                    )
                    entry.created_at = data['created_at']
                    
                    if not entry.is_expired():
                        self._cache[key] = entry
                except Exception:
                    cache_file.unlink(missing_ok=True)
        except Exception as e:
            print(f"加载缓存失败：{e}")
    
    def get_stats(self) -> dict:
        """获取缓存统计"""
        total = self._stats['hits'] + self._stats['misses']
        hit_rate = (self._stats['hits'] / total * 100) if total > 0 else 0
        
        return {
            **self._stats,
            'total_requests': total,
            'hit_rate': f"{hit_rate:.2f}%",
            'cache_size': len(self._cache),
        }
    
    def cleanup_expired(self):
        """清理所有过期缓存"""
        with self._lock:
            expired_keys = [
                key for key, entry in self._cache.items()
                if entry.is_expired()
            ]
            
            for key in expired_keys:
                del self._cache[key]
            
            if expired_keys:
                print(f"清理了 {len(expired_keys)} 条过期缓存")


# 缓存装饰器
def cached(
    ttl: Optional[int] = None,
    ttl_key: Optional[str] = None,
    use_cache: bool = True,
    cache_instance: Optional[DataCache] = None
):
    """缓存装饰器"""
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = cache_instance or global_cache
            
            force_refresh = kwargs.pop('force_refresh', False)
            skip_cache = kwargs.pop('skip_cache', False)
            
            if not use_cache or skip_cache or force_refresh:
                return func(*args, **kwargs)
            
            cache_key = cache._generate_key(func.__name__, *args, **kwargs)
            
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                return cached_data
            
            result = func(*args, **kwargs)
            
            if ttl_key and ttl_key in kwargs:
                actual_ttl = CacheConfig.DEFAULT_TTL.get(
                    kwargs[ttl_key],
                    CacheConfig.DEFAULT_TTL.get('default', 300)
                )
            elif ttl:
                actual_ttl = ttl
            else:
                actual_ttl = CacheConfig.DEFAULT_TTL.get(
                    func.__name__,
                    CacheConfig.DEFAULT_TTL.get('default', 300)
                )
            
            cache.set(cache_key, result, actual_ttl)
            
            return result
        
        return wrapper
    return decorator


# 全局缓存实例
global_cache = DataCache()


# 便捷函数
def get_cache_stats() -> dict:
    """获取缓存统计"""
    return global_cache.get_stats()


def clear_cache():
    """清空缓存"""
    global_cache.clear()


def cleanup_expired_cache():
    """清理过期缓存"""
    global_cache.cleanup_expired()


class CacheManager:
    """缓存管理器"""
    
    def __init__(self, cache: Optional[DataCache] = None):
        self.cache = cache or global_cache
    
    def get_or_set(
        self,
        key: str,
        func: Callable,
        *args,
        ttl: int = 300,
        use_cache: bool = True,
        **kwargs
    ) -> Any:
        """从缓存获取数据，如果不存在则调用函数"""
        if not use_cache:
            return func(*args, **kwargs)
        
        cached_data = self.cache.get(key)
        if cached_data is not None:
            return cached_data
        
        result = func(*args, **kwargs)
        
        self.cache.set(key, result, ttl)
        
        return result
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        return self.cache.get(key)
    
    def set(self, key: str, data: Any, ttl: int = 300):
        """设置缓存"""
        self.cache.set(key, data, ttl)
    
    def delete(self, key: str):
        """删除缓存"""
        self.cache.delete(key)
    
    def clear(self):
        """清空缓存"""
        self.cache.clear()
