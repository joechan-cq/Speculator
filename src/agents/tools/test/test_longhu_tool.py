"""longhu_tool 可用性验证

测试三个对外接口：
- get_daily_board(date, end_date)
- get_stock_detail(symbol, days)
- get_institutional_seats(start_date, end_date)

用法：
    python -m src.agents.tools.test.test_longhu_tool
    python src/agents/tools/test/test_longhu_tool.py
"""
import sys, os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.longhu_tool import LonghuTool

SYMBOL = "000063"  # 中兴通讯，龙虎榜常客
tool = LonghuTool()


def _fmt(v):
    s = str(v)
    return s if len(s) <= 160 else s[:160] + "..."


def check(label, result, allow_empty=True):
    """
    校验：
    - 返回是 dict
    - 不含 error 字段（或允许为空的场景可放宽）
    - 有 count/data 字段
    """
    ok = isinstance(result, dict) and "error" not in result and "count" in result
    if ok and not allow_empty:
        ok = result.get("count", 0) > 0
    status = "✅" if ok else "❌"
    print(f"{status} {label}: count={result.get('count') if isinstance(result, dict) else 'N/A'}, "
          f"preview={_fmt(result)}")
    return ok


def sample_row(result, idx=0):
    """打印首条记录的字段"""
    if isinstance(result, dict) and result.get("data"):
        keys = list(result["data"][idx].keys())
        print(f"   ↳ 首条字段（共 {len(keys)}）: {keys[:15]}{'...' if len(keys) > 15 else ''}")


def recent_trading_day():
    """回退到最近工作日（简单实现，不考虑节假日）"""
    d = datetime.now()
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.strftime("%Y%m%d")


def week_ago():
    d = datetime.now() - timedelta(days=10)
    return d.strftime("%Y%m%d")


print("=== LonghuTool 接口可用性验证 ===")
print(f"注册工具名: {tool.name}")
print(f"注册子方法: {list(tool.get_tool_methods().keys())}")
print(f"OpenAI schema: {[s['function']['name'] for s in tool.to_openai_tools()]}")
print("-" * 60)

# 1. 全市场日榜（默认今日 / 显式最近工作日）
print("\n[1] daily_board")
r1 = tool.get_daily_board()  # 默认今日
check("get_daily_board() 默认今日", r1, allow_empty=True)

r1b = tool.get_daily_board(date=week_ago(), end_date=recent_trading_day())
check(f"get_daily_board({week_ago()}~{recent_trading_day()})", r1b)
sample_row(r1b)

# 2. 单股龙虎榜明细
print("\n[2] stock_detail")
r2 = tool.get_stock_detail(symbol=SYMBOL, days=90)
check(f"get_stock_detail({SYMBOL}, days=90)", r2)
sample_row(r2)

# 3. 机构席位明细
print("\n[3] institutional_seats")
r3 = tool.get_institutional_seats()  # 默认近 7 天
check("get_institutional_seats() 近7天默认", r3, allow_empty=True)

r3b = tool.get_institutional_seats(start_date=week_ago(), end_date=recent_trading_day())
check(f"get_institutional_seats({week_ago()}~{recent_trading_day()})", r3b)
sample_row(r3b)

print("\n=== 完成 ===")
print("提示：某些日期无龙虎榜数据是正常情况（当日无股票上榜时 count=0）。")


if __name__ == "__main__":
    pass
