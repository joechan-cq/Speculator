"""market_data_tool 可用性验证"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.market_data_tool import MarketDataTool

SYMBOL = "600519"
tool = MarketDataTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    print(f"{status} {label}: {str(result)[:120]}")

print("=== MarketDataTool ===")
check("get_quote",           tool.get_quote(SYMBOL))
check("get_kline(daily)",    tool.get_kline(SYMBOL, period="daily", days=10))
check("get_stock_info",      tool.get_stock_info(SYMBOL))
check("get_batch_quote",     tool.get_batch_quote(["600519", "000858"]))
check("get_sector_quote",    tool.get_sector_quote("银行"))
check("get_summary",         tool.get_summary(SYMBOL))
check("get_market_overview", tool.get_market_overview())
check("get_market_sentiment",tool.get_market_sentiment())
check("get_sector_rank",     tool.get_sector_rank(rank_type="rise", top_n=5))
check("get_main_force_flow", tool.get_main_force_flow(target_type="industry"))
check("get_dragon_tiger",    tool.get_dragon_tiger_list(SYMBOL))
check("get_global_indices",  tool.get_global_indices())
check("get_margin_data",     tool.get_margin_data(SYMBOL))

if __name__ == "__main__":
    pass
