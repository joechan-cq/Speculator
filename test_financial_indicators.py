"""
测试 get_financial_indicators，symbol=601888
"""
import sys
import json
sys.path.insert(0, '.')

from src.market_data.financial_data import FinancialDataService

svc = FinancialDataService()
result = svc.get_financial_indicators("601888")

print(f"记录数：{len(result)}")
if result:
    print(f"字段：{list(result[0].keys())}")
    print("\n前 3 条：")
    print(json.dumps(result[:3], ensure_ascii=False, indent=2, default=str))
else:
    print("无数据")
