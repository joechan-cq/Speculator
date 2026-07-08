"""
LLM 参数类型强制转换工具
LLM 可能将数字以字符串形式传入（如 "36"、"-10.36%"、"1.5"），统一在此处理
"""
from typing import Optional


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
    """将 LLM 传入的参数转为 float，不处理 % 符号（用于价格、金额等纯数字字段）"""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.strip()
        try:
            return float(v) if v else default
        except (ValueError, TypeError):
            return default
    return default


def strip_pct_float(v, default: Optional[float] = None) -> Optional[float]:
    """将 LLM 传入的参数转为 float，剥掉 % 符号但不除以100（"-10.36%" → -10.36，"3%" → 3.0）
    仅用于 pnl_pct 等百分比数字字段，不适用于价格/金额"""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.replace('%', '').strip()
        try:
            return float(v) if v else default
        except (ValueError, TypeError):
            return default
    return default
