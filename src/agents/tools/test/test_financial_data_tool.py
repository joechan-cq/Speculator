"""financial_data_tool 可用性验证"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.financial_data_tool import FinancialDataTool

SYMBOL = "600519"
tool = FinancialDataTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    print(f"{status} {label}: {str(result)[:120]}")

print("=== FinancialDataTool ===")
check("get_balance_sheet",    tool.get_balance_sheet(SYMBOL))
check("get_income_statement", tool.get_income_statement(SYMBOL))
check("get_cash_flow",        tool.get_cash_flow(SYMBOL))
check("get_indicators",       tool.get_indicators(SYMBOL))
check("get_abstract",         tool.get_abstract(SYMBOL))

if __name__ == "__main__":
    pass
