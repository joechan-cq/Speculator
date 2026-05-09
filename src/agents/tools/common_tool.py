"""
Common Tool
通用工具 - 提供基础功能，如日期时间查询、数学计算等
"""

from typing import Any, Dict, Callable
import logging
from datetime import datetime
import re

from ..base_tool import BaseTool
import ast
import operator
logger = logging.getLogger(__name__)

class CommonTool(BaseTool):
    """
    通用工具
    
    提供以下功能：
    - 获取当前日期
    - 获取当前时间
    - 数学表达式计算
    - 单位转换（可选）
    """
    
    name = "common"
    description = "通用工具，提供日期时间查询、数学计算等基础功能"
    
    # 工具方法列表：(工具名，功能描述，实现方法名，参数说明，返回说明)
    tools = [
        (
            "get_date",
            "获取当前日期（格式：YYYY-MM-DD）",
            "get_current_date",
            {},  # 无需参数
            {"date": "当前日期字符串", "weekday": "星期几"}
        ),
        (
            "get_time",
            "获取当前时间（格式：HH:MM:SS）",
            "get_current_time",
            {},  # 无需参数
            {"time": "当前时间字符串", "timestamp": "Unix 时间戳"}
        ),
        (
            "get_datetime",
            "获取当前日期和时间（完整信息）",
            "get_current_datetime",
            {},  # 无需参数
            {"datetime": "完整日期时间字符串", "date": "日期", "time": "时间", "weekday": "星期几", "timestamp": "Unix 时间戳"}
        ),
        (
            "calculate",
            "计算数学表达式（支持加减乘除、幂、平方根等）",
            "calculate_expression",
            {"expression": "数学表达式字符串（如 '2 + 3 * 4', 'sqrt(16)', '2^10'）"},
            {"expression": "原始表达式", "result": "计算结果"}
        ),
    ]
    
    def __init__(self):
        """初始化工具"""
        self._initialize()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("CommonTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_current_date": self.get_current_date,
            "get_current_time": self.get_current_time,
            "get_current_datetime": self.get_current_datetime,
            "calculate_expression": self.calculate_expression,
        }
    
    # ========== 日期时间功能 ==========
    
    def get_current_date(self) -> Dict[str, Any]:
        """
        获取当前日期
        
        Returns:
            包含日期信息的字典
        """
        now = datetime.now()
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        weekday = weekdays[now.weekday()]
        
        result = {
            "date": now.strftime("%Y-%m-%d"),
            "weekday": weekday,
            "year": now.year,
            "month": now.month,
            "day": now.day
        }
        
        logger.info(f"获取当前日期：{result['date']} ({result['weekday']})")
        return result
    
    def get_current_time(self) -> Dict[str, Any]:
        """
        获取当前时间
        
        Returns:
            包含时间信息的字典
        """
        now = datetime.now()
        
        result = {
            "time": now.strftime("%H:%M:%S"),
            "timestamp": int(now.timestamp()),
            "hour": now.hour,
            "minute": now.minute,
            "second": now.second
        }
        
        logger.info(f"获取当前时间：{result['time']}")
        return result
    
    def get_current_datetime(self) -> Dict[str, Any]:
        """
        获取当前完整的日期和时间
        
        Returns:
            包含完整日期时间信息的字典
        """
        now = datetime.now()
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        weekday = weekdays[now.weekday()]
        
        result = {
            "datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "weekday": weekday,
            "timestamp": int(now.timestamp()),
            "year": now.year,
            "month": now.month,
            "day": now.day,
            "hour": now.hour,
            "minute": now.minute,
            "second": now.second
        }
        
        logger.info(f"获取当前日期时间：{result['datetime']} ({result['weekday']})")
        return result
    
    # ========== 数学计算功能 ==========
    
    def calculate_expression(self, expression: str) -> Dict[str, Any]:
        """
        计算数学表达式
        
        支持的操作：
        - 基本运算：+ - * /
        - 幂运算：^ 或 **
        - 括号：()
        - 数学函数：sqrt, sin, cos, tan, log, log10, abs, round
        - 常量：pi, e
        
        Args:
            expression: 数学表达式字符串
        
        Returns:
            包含计算结果的字典
        
        Examples:
            >>> calculate_expression("2 + 3 * 4")
            {'expression': '2 + 3 * 4', 'result': 14}
            
            >>> calculate_expression("sqrt(16)")
            {'expression': 'sqrt(16)', 'result': 4.0}
            
            >>> calculate_expression("2^10")
            {'expression': '2^10', 'result': 1024}
        """
        try:
            # 清理表达式
            expr = expression.strip()
            
            # 替换 ^ 为 **（Python 的幂运算）
            expr = expr.replace("^", "**")
            
            # 替换常用数学函数和常量
            replacements = {
                "sqrt": "math.sqrt",
                "sin": "math.sin",
                "cos": "math.cos",
                "tan": "math.tan",
                "log": "math.log",
                "log10": "math.log10",
                "abs": "abs",
                "round": "round",
                "pi": "math.pi",
                "e": "math.e",
            }
            
            for old, new in replacements.items():
                # 使用正则表达式匹配完整的单词
                expr = re.sub(r'\b' + old + r'\b', new, expr)
            
            # 安全计算
            result = self._safe_eval(expr)
            
            logger.info(f"计算表达式：{expression} = {result}")
            
            return {
                "expression": expression,
                "result": result
            }
            
        except Exception as e:
            logger.error(f"计算表达式失败：{expression}, 错误：{e}")
            return {
                "expression": expression,
                "error": f"计算失败：{str(e)}"
            }
    
    def _safe_eval(self, expression: str) -> float:
        """
        安全地计算数学表达式（防止代码注入）
        
        使用 ast 模块解析表达式，只允许安全的数学运算
        """
        # 定义允许的操作符
        operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Pow: operator.pow,
            ast.USub: operator.neg,
            ast.UAdd: operator.pos,
        }
        
        # 定义允许的函数
        import math
        functions = {
            'sqrt': math.sqrt,
            'sin': math.sin,
            'cos': math.cos,
            'tan': math.tan,
            'log': math.log,
            'log10': math.log10,
            'abs': abs,
            'round': round,
            'math.sqrt': math.sqrt,
            'math.sin': math.sin,
            'math.cos': math.cos,
            'math.tan': math.tan,
            'math.log': math.log,
            'math.log10': math.log10,
            'math.pi': math.pi,
            'math.e': math.e,
        }
        
        def eval_node(node) -> float:
            if isinstance(node, ast.Num):  # 数字
                val = node.n
                return float(val) if isinstance(val, (int, float)) else 0.0
            elif isinstance(node, ast.Constant):  # Python 3.8+
                val = node.value
                return float(val) if isinstance(val, (int, float)) else 0.0
            elif isinstance(node, ast.BinOp):  # 二元运算
                left = eval_node(node.left)
                right = eval_node(node.right)
                return operators[type(node.op)](left, right)
            elif isinstance(node, ast.UnaryOp):  # 一元运算
                operand = eval_node(node.operand)
                return operators[type(node.op)](operand)
            elif isinstance(node, ast.Call):  # 函数调用
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                    if func_name in functions:
                        args = [eval_node(arg) for arg in node.args]
                        result = functions[func_name](*args)
                        return float(result) if result is not None else 0.0
                elif isinstance(node.func, ast.Attribute):
                    if node.func.attr in functions:
                        func = functions[node.func.attr]
                        args = [eval_node(arg) for arg in node.args]
                        result = func(*args)
                        return float(result) if result is not None else 0.0
            elif isinstance(node, ast.Attribute):  # 属性访问（如 math.pi）
                if node.attr in functions:
                    value = functions[node.attr]
                    return float(value) if value is not None else 0.0
            elif isinstance(node, ast.Expression):
                return eval_node(node.body)
            
            raise ValueError(f"不支持的表达式：{type(node)}")
        
        try:
            tree = ast.parse(expression, mode='eval')
            return eval_node(tree.body)
        except Exception as e:
            raise ValueError(f"表达式解析失败：{str(e)}")


# 便捷函数
def get_current_date() -> Dict[str, Any]:
    """获取当前日期"""
    tool = CommonTool()
    return tool.get_current_date()


def get_current_time() -> Dict[str, Any]:
    """获取当前时间"""
    tool = CommonTool()
    return tool.get_current_time()


def get_current_datetime() -> Dict[str, Any]:
    """获取当前日期时间"""
    tool = CommonTool()
    return tool.get_current_datetime()


def calculate(expression: str) -> Dict[str, Any]:
    """计算数学表达式"""
    tool = CommonTool()
    return tool.calculate_expression(expression)
