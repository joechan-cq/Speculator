"""
Fundamental Data Test
基本面数据测试
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, project_root)

from src.market_data.fundamental_data import FundamentalDataService


def test_get_main_stock_holder():
    """测试获取主要股东"""
    print("\n" + "="*60)
    print("测试：get_main_stock_holder - 获取主要股东")
    print("="*60)
    
    fundamental = FundamentalDataService()
    
    # 测试获取贵州茅台主要股东
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    data_list = fundamental.get_main_stock_holder(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
        
        # 显示前 10 大股东
        print(f"\n前 10 大股东:")
        for i, holder in enumerate(data_list[:10], 1):
            print(f"{i}. {holder.get('股东名称', 'N/A')}: "
                  f"{holder.get('持股数量', 0):,.0f}股 "
                  f"({holder.get('持股比例', 0):.2f}%) - "
                  f"{holder.get('截至日期', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def run_all_tests():
    """运行所有测试"""
    print("="*60)
    print("开始测试 FundamentalDataService")
    print("="*60)
    
    tests = [
        ("1. 主要股东", test_get_main_stock_holder),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result is not None))
        except Exception as e:
            print(f"\n✗ {name} 测试失败：{e}")
            results.append((name, False))
    
    # 打印测试总结
    print("\n" + "="*60)
    print("测试总结")
    print("="*60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for name, success in results:
        status = "✓ 通过" if success else "✗ 失败"
        print(f"{name}: {status}")
    
    print(f"\n总计：{passed}/{total} 个测试通过")
    print("="*60)


if __name__ == "__main__":
    run_all_tests()
