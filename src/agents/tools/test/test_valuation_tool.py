"""valuation_tool 可用性验证"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.valuation_tool import ValuationTool

SYMBOL = "600519"
tool = ValuationTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    print(f"{status} {label}: {str(result)[:120]}")

print("=== ValuationTool ===")
check("get_metrics",          tool.get_metrics(SYMBOL))
check("get_pe_percentile",    tool.get_pe_percentile(SYMBOL, months=36))
check("get_pe_history",       tool.get_pe_history(SYMBOL, months=3))
check("get_pe_valuation_range",tool.get_pe_valuation_range(SYMBOL, months=36))

if __name__ == "__main__":
    pass
