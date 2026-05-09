"""
Kline Data Service Tests
K 线数据服务测试
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kline_data import KlineSourceManager


def test_get_kline_daily():
    """测试获取日 K 线数据"""
    manager = KlineSourceManager()
    result = manager.get_kline(
        symbol="600519",
        period="daily",
        start_date="20240101",
        end_date="20240131"
    )
    
    print(f"\n=== 测试日 K 线数据 ===")
    print(f"返回数据条数：{len(result)}")
    
    # 检查是否有数据
    assert len(result) > 0, "应该返回数据"
    
    # 检查必要字段
    required_fields = ["date", "open", "high", "low", "close", "volume"]
    first_bar = result[0]
    
    print(f"\n第一条数据：")
    for field in required_fields:
        assert field in first_bar, f"缺少必需字段：{field}"
        print(f"  {field}: {first_bar[field]}")
    
    print("✅ 日 K 线数据测试通过")


def test_get_kline_5min():
    """测试获取 5 分钟 K 线数据"""
    manager = KlineSourceManager()
    # 使用最近的日期范围
    result = manager.get_kline(
        symbol="600519",
        period="5",
        start_date="20260101",
        end_date="20261231"
    )
    
    print(f"\n=== 测试 5 分钟 K 线数据 ===")
    print(f"返回数据条数：{len(result)}")
    
    if len(result) > 0:
        first_bar = result[0]
        required_fields = ["date", "open", "high", "low", "close", "volume"]
        
        print(f"\n第一条数据：")
        for field in required_fields:
            assert field in first_bar, f"缺少必需字段：{field}"
            print(f"  {field}: {first_bar[field]}")
        
        print("✅ 5 分钟 K 线数据测试通过")
    else:
        print("⚠️ 无数据")


def test_get_kline_15min():
    """测试获取 15 分钟 K 线数据"""
    manager = KlineSourceManager()
    result = manager.get_kline(
        symbol="600519",
        period="15",
        start_date="20260101",
        end_date="20261231"
    )
    
    print(f"\n=== 测试 15 分钟 K 线数据 ===")
    print(f"返回数据条数：{len(result)}")
    
    if len(result) > 0:
        first_bar = result[0]
        required_fields = ["date", "open", "high", "low", "close", "volume"]
        
        print(f"\n第一条数据：")
        for field in required_fields:
            assert field in first_bar, f"缺少必需字段：{field}"
            print(f"  {field}: {first_bar[field]}")
        
        print("✅ 15 分钟 K 线数据测试通过")
    else:
        print("⚠️ 无数据")


def test_get_kline_60min():
    """测试获取 60 分钟 K 线数据"""
    manager = KlineSourceManager()
    result = manager.get_kline(
        symbol="600519",
        period="60",
        start_date="20260101",
        end_date="20261231"
    )
    
    print(f"\n=== 测试 60 分钟 K 线数据 ===")
    print(f"返回数据条数：{len(result)}")
    
    if len(result) > 0:
        first_bar = result[0]
        required_fields = ["date", "open", "high", "low", "close", "volume"]
        
        print(f"\n第一条数据：")
        for field in required_fields:
            assert field in first_bar, f"缺少必需字段：{field}"
            print(f"  {field}: {first_bar[field]}")
        
        print("✅ 60 分钟 K 线数据测试通过")
    else:
        print("⚠️ 无数据")


def test_get_kline_with_different_symbols():
    """测试不同市场的股票（沪市和深市）"""
    manager = KlineSourceManager()
    
    # 测试沪市股票（600 开头）
    print(f"\n=== 测试沪市股票 (600519) ===")
    result_sh = manager.get_kline(
        symbol="600519",
        period="daily",
        start_date="20240101",
        end_date="20240110"
    )
    print(f"沪市股票数据条数：{len(result_sh)}")
    assert len(result_sh) > 0, "沪市股票应该返回数据"
    print("✅ 沪市股票测试通过")
    
    # 测试深市股票（000 开头）
    print(f"\n=== 测试深市股票 (000858) ===")
    result_sz = manager.get_kline(
        symbol="000858",
        period="daily",
        start_date="20240101",
        end_date="20240110"
    )
    print(f"深市股票数据条数：{len(result_sz)}")
    assert len(result_sz) > 0, "深市股票应该返回数据"
    print("✅ 深市股票测试通过")


def test_get_kline_period_variations():
    """测试周期参数的不同写法（如 "5" 和 "5min"）"""
    manager = KlineSourceManager()
    
    # 测试 "5" 写法
    print(f"\n=== 测试周期参数 '5' ===")
    result_5 = manager.get_kline(
        symbol="600519",
        period="5",
        start_date="20260101",
        end_date="20261231"
    )
    print(f"period='5' 数据条数：{len(result_5)}")
    
    # 测试 "5min" 写法
    print(f"\n=== 测试周期参数 '5min' ===")
    result_5min = manager.get_kline(
        symbol="600519",
        period="5min",
        start_date="20260101",
        end_date="20261231"
    )
    print(f"period='5min' 数据条数：{len(result_5min)}")
    
    # 两种写法应该返回相同数量的数据
    if len(result_5) > 0 and len(result_5min) > 0:
        assert len(result_5) == len(result_5min), "两种周期写法应该返回相同数量的数据"
        print("✅ 周期参数不同写法测试通过")
    else:
        print("⚠️ 无数据，跳过比较")


def test_get_source_status():
    """测试获取数据源状态"""
    manager = KlineSourceManager()
    status = manager.get_source_status()
    
    print(f"\n=== 测试数据源状态 ===")
    print(f"数据源状态：{status}")
    
    # 检查是否包含所有数据源
    expected_sources = ["em", "sina"]
    for source in expected_sources:
        assert source in status, f"应该包含数据源：{source}"
        print(f"\n数据源 {source}:")
        print(f"  优先级：{status[source]['priority']}")
        print(f"  最后成功：{status[source]['last_success']}")
        print(f"  最后错误：{status[source]['last_error']}")
        print(f"  错误次数：{status[source]['error_count']}")
    
    print("\n✅ 数据源状态测试通过")


if __name__ == "__main__":
    print("=" * 80)
    print("K 线数据服务测试")
    print("=" * 80)
    
    tests = [
        ("日 K 线数据", test_get_kline_daily),
        ("5 分钟 K 线数据", test_get_kline_5min),
        ("15 分钟 K 线数据", test_get_kline_15min),
        ("60 分钟 K 线数据", test_get_kline_60min),
        ("不同市场股票", test_get_kline_with_different_symbols),
        ("周期参数不同写法", test_get_kline_period_variations),
        ("数据源状态", test_get_source_status),
    ]
    
    for test_name, test_func in tests:
        try:
            test_func()
        except Exception as e:
            print(f"\n❌ {test_name} 测试失败：{e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)
