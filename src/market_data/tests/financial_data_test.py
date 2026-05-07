"""
Financial Data Service Tests
测试 financial_data.py 模块的所有函数
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, project_root)

import pandas as pd
from src.market_data.financial_data import FinancialDataService


def test_get_balance_sheet():
    """测试获取资产负债表"""
    print("\n" + "="*60)
    print("测试：get_balance_sheet - 获取资产负债表")
    print("="*60)
    
    financial = FinancialDataService()
    
    # 测试获取贵州茅台资产负债表（按报告期）
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    print("报表类型：report (按报告期)")
    df = financial.get_balance_sheet(symbol)
    
    if df is not None and not df.empty:
        print(f"✓ 获取成功，共 {len(df)} 条记录")
        print(f"\n数据字段：{df.columns.tolist()}")
        # print(f"\n最新数据:")
        # print(df.head(50).to_string())
    else:
        print("✗ 获取失败或数据为空")
    
    return df


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*80)
    print("开始测试 financial_data.py 模块的所有函数")
    print("="*80)
    
    tests = [
        ("1. 资产负债表", test_get_balance_sheet),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            # DataFrame 的特殊判断
            if isinstance(result, pd.DataFrame):
                results.append((test_name, "✓ 通过" if not result.empty else "✗ 失败"))
            else:
                results.append((test_name, "✓ 通过" if result else "✗ 失败"))
        except Exception as e:
            print(f"\n✗ 测试异常：{e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, f"✗ 异常：{e}"))
    
    # 打印测试总结
    print("\n" + "="*80)
    print("测试总结")
    print("="*80)
    for test_name, status in results:
        print(f"{test_name}: {status}")
    
    passed = sum(1 for _, status in results if "✓" in status)
    total = len(results)
    print(f"\n总计：{passed}/{total} 个测试通过")
    print("="*80)


if __name__ == "__main__":
    run_all_tests()
