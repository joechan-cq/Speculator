"""smart_news_tool 可用性验证"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.smart_news_tool import SmartNewsTool
import json

SYMBOL = "600519"
tool = SmartNewsTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    # 额外验证 JSON 序列化（确保不含 datetime 对象）
    try:
        json.dumps(result, ensure_ascii=False)
        json_ok = ""
    except TypeError as e:
        json_ok = f" ⚠️ JSON序列化失败: {e}"
        ok = False
        status = "❌"
    print(f"{status} {label}: {str(result)[:120]}{json_ok}")

print("=== SmartNewsTool ===")
check("get_stock_news",  tool.get_stock_news(SYMBOL, hours=24, limit=5))
check("get_sector_news", tool.get_sector_news("银行", hours=24, limit=5))
check("get_market_news", tool.get_market_news(hours=24, limit=5))

if __name__ == "__main__":
    pass
