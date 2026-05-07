"""
Market Overview Service Tests
市场概览服务测试
"""

import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from src.market_data.market_overview import MarketOverviewService


def test_get_market_sentiment():
    """测试获取市场情绪指标"""
    print("\n" + "="*60)
    print("测试：get_market_sentiment - 获取市场情绪指标")
    print("="*60)
    
    service = MarketOverviewService()
    
    print("\n获取市场情绪数据...")
    result = service.get_market_sentiment()
    
    if result:
        print(f"✓ 获取成功")
        print(f"\n数据字段：{list(result.keys())}")
        print(f"\n市场情绪:")
        print(f"  上涨家数：{result.get('rise_count', 'N/A')}")
        print(f"  下跌家数：{result.get('fall_count', 'N/A')}")
        print(f"  涨停家数：{result.get('limit_up', 'N/A')}")
        print(f"  跌停家数：{result.get('limit_down', 'N/A')}")
        print(f"  市场情绪：{result.get('sentiment', 'N/A')}")
        print(f"  统计日期：{result.get('date', 'N/A')}")
        
        # 验证数据完整性
        required_fields = ['rise_count', 'fall_count', 'sentiment']
        missing_fields = [f for f in required_fields if f not in result]
        
        if missing_fields:
            print(f"\n⚠ 缺少字段：{missing_fields}")
        else:
            print(f"\n✓ 数据完整")
    else:
        print("✗ 获取失败或数据为空")
    
    return result


def test_get_global_indices():
    """测试获取全球主要股指行情"""
    print("\n" + "="*60)
    print("测试：get_global_indices - 获取全球主要股指行情")
    print("="*60)
    
    service = MarketOverviewService()
    
    print("\n获取全球股指数据...")
    data_list = service.get_global_indices()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个指数")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n主要股指行情:")
        
        # 显示主要股指
        major_indices = ['上证指数', '深证成指', '沪深 300', '恒生指数', '日经 225', 
                        '纳斯达克', '标普 500', '道琼斯', '德国 DAX30', '英国富时 100']
        
        for i, item in enumerate(data_list[:15], 1):
            name = item.get('名称', 'N/A')
            price = item.get('最新价', 'N/A')
            change = item.get('涨跌幅', 'N/A')
            marker = "★" if name in major_indices else " "
            print(f"{marker} {i}. {name} - {price} ({change:+.2f}%)")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_commodity_prices():
    """测试获取大宗商品现货价格"""
    print("\n" + "="*60)
    print("测试：get_commodity_prices - 获取大宗商品现货价格")
    print("="*60)
    
    service = MarketOverviewService()
    
    print("\n获取大宗商品价格...")
    data_list = service.get_commodity_prices()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个商品")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n主要商品价格:")
        
        # 显示主要商品
        for i, item in enumerate(data_list[:10], 1):
            symbol = item.get('symbol', 'N/A')
            symbol_name = item.get('symbol_name', 'N/A')
            spot_price = item.get('spot_price', 'N/A')
            near_contract = item.get('near_contract', 'N/A')
            dominant_contract = item.get('dominant_contract', 'N/A')
            print(f"{i}. {symbol_name}({symbol}) - 现货：{spot_price} "
                  f"近月：{near_contract} 主力：{dominant_contract}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_exchange_rate():
    """测试获取人民币汇率"""
    print("\n" + "="*60)
    print("测试：get_exchange_rate - 获取人民币汇率")
    print("="*60)
    
    service = MarketOverviewService()
    
    print("\n获取最近 7 天汇率数据...")
    result = service.get_exchange_rate()
    
    if result:
        print(f"✓ 获取成功")
        print(f"\n数据字段：{list(result.keys())}")
        
        latest_rate = result.get('usd_cny', 0)
        data_list = result.get('data', [])
        
        print(f"\n最新汇率：{latest_rate}")
        print(f"\n最近 7 天汇率数据（共 {len(data_list)} 条）:")
        
        # 显示最近 7 天的汇率
        for i, item in enumerate(data_list, 1):
            date = item.get('日期', 'N/A')
            middle_rate = item.get('央行中间价', 'N/A')
            buy_rate = item.get('中行汇买价', 'N/A')
            sell_rate = item.get('中行钞卖价/汇卖价', 'N/A')
            print(f"{i}. {date} - 中间价：{middle_rate} "
                  f"汇买价：{buy_rate} 汇卖价：{sell_rate}")
    else:
        print("✗ 获取失败或数据为空")
    
    return result


def run_all_tests():
    """运行所有测试"""
    print("="*60)
    print("开始测试 MarketOverviewService")
    print("="*60)
    
    tests = [
        ("1. 市场情绪指标", test_get_market_sentiment),
        ("2. 全球股指行情", test_get_global_indices),
        ("3. 大宗商品价格", test_get_commodity_prices),
        ("4. 人民币汇率", test_get_exchange_rate),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, bool(result)))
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
