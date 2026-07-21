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


def strip_pct_float(v, default: Optional[float] = None) -> Optional[float]:
    """将 LLM 传入的参数转为 float，剥掉 % 符号但不除以100（"-10.36%" → -10.36，"3%" → 3.0）
    仅用于 pnl_pct 等百分比数字字段，不适用于价格/金额。要求带 % 符号，纯数字传入会告警。"""
    if v is None:
        return default
    if isinstance(v, (int, float)):
        _logger.warning(f"strip_pct_float: 收到纯数字 {v!r}，期望带 % 符号的字符串（如 '5.23%'），可能导致存储错误")
        return float(v)
    if isinstance(v, str):
        if '%' not in v:
            _logger.warning(f"strip_pct_float: 收到不带 % 的字符串 {v!r}，期望如 '5.23%'")
        v = v.replace(',', '').replace('+', '').replace('%', '').strip()
        try:
            return float(v) if v else default
        except (ValueError, TypeError):
            return default
    return default
