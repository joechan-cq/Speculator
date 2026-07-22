"""
LLM 参数类型强制转换工具
LLM 可能将数字以字符串形式传入（如 "36"、"-10.36%"、"1.5"），统一在此处理
"""
import logging
from typing import Optional

_logger = logging.getLogger(__name__)


def to_int(v, default: Optional[int] = None) -> Optional[int]:
    """将 LLM 传入的参数强制转为 int，支持字符串形式"""
    if v is None:
        return default
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v)
    if isinstance(v, str):
        v = v.replace('%', '').strip()
        try:
            return int(float(v)) if v else default
        except (ValueError, TypeError):
            return default
    return default


def to_float(v, default: Optional[float] = None) -> Optional[float]:
    """将 LLM 传入的参数转为 float，支持 % 符号（"-10.36%" → -0.1036，"-8578" → -8578.0）"""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        has_pct = '%' in v
        v = v.replace(',', '').replace('+', '').replace('%', '').strip()
        try:
            result = float(v) if v else default
            if result is not None and has_pct:
                return result / 100
            return result
        except (ValueError, TypeError):
            return default
    return default