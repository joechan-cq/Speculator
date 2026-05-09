"""
Valuation Data Service Tests
估值数据服务测试
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, project_root)

from src.market_data.valuation_data import ValuationDataService


def test_get_stock_pe_pb():
    """测试获取股票 PE/PB 数据"""
    print("\n" + "="*60)
    print("测试：get_stock_pe_pb - 获取股票 PE/PB 数据")
    print("="*60)
    
    service = ValuationDataService()
    
    # 测试平安银行
    symbol = "600000"  # 浦发银行
    print(f"\n获取 {symbol} 的 PE/PB 数据...")
    
    data_list = service.get_stock_pe_pb(symbol)
    
    if data_list:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新估值数据:")
        latest = data_list[-1]
        print(f"  数据日期：{latest.get('数据日期', 'N/A')}")
        print(f"  收盘价：{latest.get('当日收盘价', 'N/A')}")
        print(f"  市盈率 (TTM): {latest.get('市盈率 TTM', 'N/A')}")
        print(f"  市盈率 (静): {latest.get('市盈率', 'N/A')}")
        print(f"  市净率：{latest.get('市净率', 'N/A')}")
        print(f"  PEG: {latest.get('PEG', 'N/A')}")
        print(f"  市销率：{latest.get('市销率', 'N/A')}")
        print(f"  市现率：{latest.get('市现率', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_stock_valuation():
    """测试获取股票综合估值指标"""
    print("\n" + "="*60)
    print("测试：get_stock_valuation - 获取股票综合估值指标")
    print("="*60)
    
    service = ValuationDataService()
    
    symbol = "600000"  # 浦发银行
    print(f"\n获取 {symbol} 的估值指标...")
    
    valuation = service.get_stock_valuation(symbol)
    
    if valuation:
        print(f"✓ 获取成功")
        print(f"\n估值指标:")
        print(f"  市盈率 (PE): {valuation.get('pe', 'N/A')}")
        print(f"  市盈率 (TTM): {valuation.get('pe_ttm', 'N/A')}")
        print(f"  市净率 (PB): {valuation.get('pb', 'N/A')}")
        print(f"  市销率 (PS): {valuation.get('ps', 'N/A')}")
        print(f"  PEG: {valuation.get('peg', 'N/A')}")
        print(f"  市现率 (PCF): {valuation.get('pcf', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return valuation


def test_get_pe_history():
    """测试获取历史 PE 数据"""
    print("\n" + "="*60)
    print("测试：get_pe_history - 获取历史 PE 数据")
    print("="*60)
    
    service = ValuationDataService()
    
    symbol = "600000"  # 浦发银行
    months = 36  # 3 年
    print(f"\n获取 {symbol} 最近 {months} 个月的历史 PE 数据...")
    
    data_list = service.get_pe_history(symbol, months)
    
    if data_list:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最新 5 条数据:")
        for record in data_list[:5]:
            print(f"  日期：{record.get('数据日期', 'N/A')}, "
                  f"PE TTM: {record.get('市盈率 TTM', 'N/A')}, "
                  f"PE 静：{record.get('市盈率', 'N/A')}")
        print(f"\n最早 5 条数据:")
        for record in data_list[-5:]:
            print(f"  日期：{record.get('数据日期', 'N/A')}, "
                  f"PE TTM: {record.get('市盈率 TTM', 'N/A')}, "
                  f"PE 静：{record.get('市盈率', 'N/A')}")
        
        # 统计信息
        pe_ttm_values: list[float] = []
        for r in data_list:
            val = r.get('市盈率 TTM')
            if val is not None:
                pe_ttm_values.append(float(val))
        if pe_ttm_values:
            print(f"\n市盈率 TTM 统计:")
            print(f"  最大值：{max(pe_ttm_values):.2f}")
            print(f"  最小值：{min(pe_ttm_values):.2f}")
            print(f"  平均值：{sum(pe_ttm_values)/len(pe_ttm_values):.2f}")
            sorted_pe = sorted(pe_ttm_values)
            print(f"  中位数：{sorted_pe[len(sorted_pe)//2]:.2f}")
            print(f"  当前值：{pe_ttm_values[0]:.2f}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_pe_valuation_range():
    """测试获取 PE 估值区间"""
    print("\n" + "="*60)
    print("测试：get_pe_valuation_range - 获取 PE 估值区间")
    print("="*60)
    
    service = ValuationDataService()
    
    symbol = "600000"  # 浦发银行
    months = 60  # 5 年
    print(f"\n获取 {symbol} 最近 {months} 个月的 PE 估值区间...")
    
    result = service.get_pe_valuation_range(symbol, months)
    
    if result:
        print(f"✓ 获取成功")
        print(f"\n估值区间:")
        print(f"  当前 PE: {result.get('current_pe', 'N/A'):.2f}")
        print(f"  历史分位点：{result.get('percentile', 0):.2f}%")
        print(f"  估值水平：{result.get('valuation_level', 'N/A')}")
        print(f"  操作建议：{result.get('suggestion', 'N/A')}")
        
        pe_range_result = result.get('pe_range')
        if pe_range_result and isinstance(pe_range_result, dict):
            print(f"\nPE 历史范围:")
            print(f"  最小值：{pe_range_result.get('min', 0):.2f}")
            print(f"  最大值：{pe_range_result.get('max', 0):.2f}")
            print(f"  中位数：{pe_range_result.get('median', 0):.2f}")
        
        # 验证返回数据结构
        required_keys = ['current_pe', 'percentile', 'valuation_level', 'suggestion', 'pe_range']
        missing_keys = [key for key in required_keys if key not in result]
        if missing_keys:
            print(f"\n⚠ 警告：缺少关键字段：{missing_keys}")
        else:
            print(f"\n✓ 数据结构完整")
    else:
        print("✗ 获取失败或数据为空")
    
    return result


def run_all_tests():
    """运行所有测试"""
    print("="*60)
    print("开始测试 ValuationDataService")
    print("="*60)
    
    tests = [
        ("1. 股票 PE/PB 数据", test_get_stock_pe_pb),
        ("2. 股票综合估值指标", test_get_stock_valuation),
        ("3. 历史 PE 数据", test_get_pe_history),
        ("4. PE 估值区间", test_get_pe_valuation_range),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            # DataFrame 需要检查是否为空
            if hasattr(result, 'empty'):
                results.append((name, not result.empty))
            else:
                results.append((name, bool(result)))
        except Exception as e:
            print(f"\n✗ {name} 测试失败：{e}")
            import traceback
            traceback.print_exc()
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
