#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
资本流数据模块测试
测试 capital_flow.py 中的所有函数

使用方法:
    cd /Users/joechan/Desktop/Github/Speculator
    python src/market_data/tests/capital_flow_test.py
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
current_dir = Path(__file__).parent
project_root = current_dir.parent.parent.parent
sys.path.insert(0, str(project_root))

# 现在可以导入模块
from src.market_data.capital_flow import CapitalFlowService

def test_get_stock_fund_flow():
    """测试获取个股资金流向"""
    print("\n" + "="*60)
    print("测试：get_stock_fund_flow - 获取个股资金流向")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    # 测试获取贵州茅台资金流
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    data_list = capital_flow.get_stock_fund_flow(symbol)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_main_force_flow():
    """测试获取主力资金流向摘要"""
    print("\n" + "="*60)
    print("测试：get_main_force_flow - 获取主力资金流向摘要")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    # 测试获取贵州茅台主力资金流
    symbol = "600519"
    print(f"\n测试股票：{symbol} (贵州茅台)")
    result = capital_flow.get_main_force_flow(symbol)
    
    if result:
        print("✓ 获取成功")
        print(f"\n主力资金流摘要:")
        for key, value in result.items():
            print(f"  {key}: {value}")
    else:
        print("✗ 获取失败或数据为空")
    
    return result

def test_get_northbound_flow_daily():
    """测试获取北向资金每日流入数据"""
    print("\n" + "="*60)
    print("测试：get_northbound_flow_daily - 获取北向资金每日流入数据")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    print("\n获取北向资金每日流入数据...")
    data_list = capital_flow.get_northbound_flow_daily()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新数据:")
        print(data_list[0])
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list

def test_get_dragon_tiger_list():
    """测试获取龙虎榜数据"""
    print("\n" + "="*60)
    print("测试：get_dragon_tiger_list - 获取龙虎榜数据")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    # 测试获取今日龙虎榜
    print("\n获取今日龙虎榜数据...")
    data_list = capital_flow.get_dragon_tiger_list()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n前 5 条数据:")
        for i, item in enumerate(data_list[:5], 1):
            print(f"\n  {i}. {item}")
    else:
        print("✗ 获取失败或数据为空（可能今日无股票上榜）")
    
    return data_list

def test_get_industry_fund_flow_rank():
    """测试获取行业资金净流入排行"""
    print("\n" + "="*60)
    print("测试：get_industry_fund_flow_rank - 获取行业资金净流入排行")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    # 测试获取即时行业资金流排行
    print("\n获取即时行业资金流排行...")
    data_list = capital_flow.get_industry_fund_flow_rank()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个行业")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n净流入前 10 的行业:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"  {i}. {item.get('行业', item)}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_concept_fund_flow():
    """测试获取概念板块资金流向排行"""
    print("\n" + "="*60)
    print("测试：get_concept_fund_flow - 获取概念板块资金流向排行")
    print("="*60)
    
    capital_flow = CapitalFlowService()
    
    # 测试获取即时概念资金流排行
    print("\n获取即时概念资金流排行...")
    data_list = capital_flow.get_concept_fund_flow()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个概念")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n净流入前 10 的概念:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"  {i}. {item.get('行业', item)}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list

def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*80)
    print("开始测试 capital_flow.py 模块的所有函数")
    print("="*80)
    
    tests = [
        ("1. 个股资金流向", test_get_stock_fund_flow),
        ("2. 主力资金流摘要", test_get_main_force_flow),
        ("3. 北向资金每日流入", test_get_northbound_flow_daily),
        ("4. 龙虎榜数据", test_get_dragon_tiger_list),
        ("5. 行业资金流排行", test_get_industry_fund_flow_rank),
        ("6. 概念资金流排行", test_get_concept_fund_flow),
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
