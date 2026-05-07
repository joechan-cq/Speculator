"""
Financial Data Service Tests
测试 financial_data.py 模块的所有函数
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, project_root)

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
    data_list = financial.get_balance_sheet(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_income_statement():
    """测试获取利润表"""
    print("\n" + "="*60)
    print("测试：get_income_statement - 获取利润表")
    print("="*60)
    
    financial = FinancialDataService()
    
    # 测试获取贵州茅台利润表（按报告期）
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    print("报表类型：report (按报告期)")
    data_list = financial.get_income_statement(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_cash_flow_statement():
    """测试获取现金流量表"""
    print("\n" + "="*60)
    print("测试：get_cash_flow_statement - 获取现金流量表")
    print("="*60)
    
    financial = FinancialDataService()
    
    # 测试获取贵州茅台现金流量表（按报告期）
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    print("报表类型：report (按报告期)")
    data_list = financial.get_cash_flow_statement(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_financial_indicators():
    """测试获取主要财务指标"""
    print("\n" + "="*60)
    print("测试：get_financial_indicators - 获取主要财务指标")
    print("="*60)
    
    financial = FinancialDataService()
    
    # 测试获取贵州茅台财务指标
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    data_list = financial.get_financial_indicators(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_financial_abstract():
    """测试获取财务摘要"""
    print("\n" + "="*60)
    print("测试：get_financial_abstract - 获取财务摘要")
    print("="*60)
    
    financial = FinancialDataService()
    
    # 测试获取贵州茅台财务摘要
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    data_list = financial.get_financial_abstract(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*80)
    print("开始测试 financial_data.py 模块的所有函数")
    print("="*80)
    
    tests = [
        ("1. 资产负债表", test_get_balance_sheet),
        ("2. 利润表", test_get_income_statement),
        ("3. 现金流量表", test_get_cash_flow_statement),
        ("4. 财务指标", test_get_financial_indicators),
        ("5. 财务摘要", test_get_financial_abstract),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            # 列表的特殊判断
            if isinstance(result, list):
                results.append((test_name, "✓ 通过" if len(result) > 0 else "✗ 失败"))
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
