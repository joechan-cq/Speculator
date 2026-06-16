"""industry_tool 可用性验证"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.industry_tool import IndustryTool

SYMBOL = "600519"
tool = IndustryTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    print(f"{status} {label}: {str(result)[:120]}")

print("=== IndustryTool ===")
check("get_list",           tool.get_list())
check("get_quote(银行)",    tool.get_quote("银行"))
check("get_fund_flow(即时)",tool.get_fund_flow(rank_type="即时"))
check("get_rank(rise)",     tool.get_rank(rank_type="rise"))
check("get_stock_industry", tool.get_stock_industry(SYMBOL))

if __name__ == "__main__":
    pass
