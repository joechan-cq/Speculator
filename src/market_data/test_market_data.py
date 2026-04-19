#!/usr/bin/env python3
"""
Market Data Module Test
测试市场数据模块功能
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.market_data import MarketData, Stock, get_cache_stats, clear_cache
import time


def test_basic_usage():
    """测试基础功能"""
    print("=" * 60)
    print("测试 1: 基础功能")
    print("=" * 60)
    
    md = MarketData()
    
    try:
        # 测试 1: 获取价格
        print("\n[1/4] 获取板块价格...")
        price = md.get_price("半导体")
        print(f"✅ 半导体板块当前价格：{price}")
        
        # 测试 2: 获取 K 线
        print("\n[2/4] 获取板块 K 线数据...")
        kline = md.get_kline("半导体", period="day", days=5)
        print(f"✅ K 线数据形状：{kline.shape}")
        print(kline.tail(3))
        
        # 测试 3: 获取板块信息
        print("\n[3/4] 获取板块基本信息...")
        info = md.get_stock_info("半导体")
        print(f"✅ 半导体板块信息获取成功")
        
        # 测试 4: 批量获取行情
        print("\n[4/4] 批量获取板块行情...")
        codes = ["半导体", "白酒", "银行"]
        quotes = md.get_quotes(codes)
        for code, quote in quotes.items():
            print(f"✅ {code}: {quote.current_price} ({quote.change_percent}%)")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_stock_object():
    """测试 Stock 对象"""
    print("\n" + "=" * 60)
    print("测试 2: Stock 对象")
    print("=" * 60)
    
    try:
        # 创建板块对象
        print("\n[1/5] 创建 Stock 对象...")
        stock = Stock("半导体")
        print(f"✅ 创建成功：{stock}")
        
        # 获取行情
        print("\n[2/5] 获取实时行情...")
        quote = stock.quote()
        print(f"✅ 最新价：{quote.current_price}，涨跌幅：{quote.change_percent}%")
        
        # 获取 K 线
        print("\n[3/5] 获取 K 线数据...")
        kline = stock.kline(period="day", days=10)
        print(f"✅ K 线数据：{len(kline)}条")
        
        # 获取信息
        print("\n[4/5] 获取基本信息...")
        info = stock.info()
        print(f"✅ 板块信息获取成功")
        
        # 判断涨跌停
        print("\n[5/5] 涨跌判断...")
        if stock.is_limit_up():
            print("⚠️  涨停！")
        elif stock.is_limit_down():
            print("⚠️  跌停！")
        else:
            print(f"✅ 正常交易，涨跌幅：{quote.change_percent}%")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_cache():
    """测试缓存功能"""
    print("\n" + "=" * 60)
    print("测试 3: 缓存功能")
    print("=" * 60)
    
    md = MarketData()
    
    try:
        # 测试 1: 首次获取（无缓存）
        print("\n[1/6] 首次获取价格（无缓存）...")
        start = time.time()
        price1 = md.get_price("半导体")
        time1 = time.time() - start
        print(f"✅ 价格：{price1}，耗时：{time1:.3f}秒")
        
        # 测试 2: 再次获取（使用缓存）
        print("\n[2/6] 再次获取（使用缓存）...")
        start = time.time()
        price2 = md.get_price("半导体")
        time2 = time.time() - start
        print(f"✅ 价格：{price2}，耗时：{time2:.3f}秒")
        print(f"   性能提升：{time1/time2:.1f}x" if time2 > 0 else "")
        
        # 测试 3: 强制刷新
        print("\n[3/6] 强制刷新（跳过缓存）...")
        start = time.time()
        price3 = md.get_price("半导体", use_cache=False)
        time3 = time.time() - start
        print(f"✅ 价格：{price3}，耗时：{time3:.3f}秒")
        
        # 测试 4: 查看缓存统计
        print("\n[4/6] 查看缓存统计...")
        stats = get_cache_stats()
        print(f"✅ 缓存统计:")
        print(f"   命中次数：{stats['hits']}")
        print(f"   未命中次数：{stats['misses']}")
        print(f"   命中率：{stats['hit_rate']}")
        print(f"   缓存大小：{stats['cache_size']}")
        
        # 测试 5: Stock 对象缓存
        print("\n[5/6] Stock 对象缓存测试...")
        stock = Stock("半导体")
        
        start = time.time()
        quote1 = stock.quote()
        time1 = time.time() - start
        
        start = time.time()
        quote2 = stock.quote()
        time2 = time.time() - start
        
        print(f"   首次：{time1:.3f}秒，缓存：{time2:.3f}秒")
        print(f"   性能提升：{time1/time2:.1f}x" if time2 > 0 else "")
        
        # 测试 6: 清空缓存
        print("\n[6/6] 清空缓存...")
        clear_cache()
        stats = get_cache_stats()
        print(f"✅ 缓存已清空，当前大小：{stats['cache_size']}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_data_models():
    """测试数据模型"""
    print("\n" + "=" * 60)
    print("测试 4: 数据模型")
    print("=" * 60)
    
    try:
        from src.market_data import Quote, StockInfo
        
        # 测试 Quote
        print("\n[1/2] Quote 模型...")
        stock = Stock("半导体")
        quote = stock.quote()
        
        print(f"✅ Quote 对象:")
        print(f"   最新价：{quote.current_price}")
        print(f"   涨跌幅：{quote.change_percent}%")
        print(f"   成交量：{quote.volume}")
        print(f"   字符串：{quote}")
        
        # 测试 StockInfo
        print("\n[2/2] StockInfo 模型...")
        info = stock.info()
        
        print(f"✅ StockInfo 对象:")
        print(f"   名称：半导体")
        print(f"   板块涨幅：{info.industry if hasattr(info, 'industry') else 'N/A'}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("\n" + "📊" * 30)
    print("Market Data Module - 测试套件")
    print("📊" * 30 + "\n")
    
    # 运行测试
    results = []
    
    results.append(("基础功能", test_basic_usage()))
    results.append(("Stock 对象", test_stock_object()))
    results.append(("缓存功能", test_cache()))
    results.append(("数据模型", test_data_models()))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{status} - {name}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print(f"\n总计：{passed}/{total} 通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！")
    else:
        print(f"\n⚠️  有 {total - passed} 个测试失败")


if __name__ == "__main__":
    main()
