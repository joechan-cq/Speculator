#!/usr/bin/env python3
"""
新闻采集模块测试
"""
import sys
sys.path.insert(0, '/Users/joechan/Desktop/Github/Speculator')

from src.collector import NewsCollector


def test_collect_stock_news():
    """测试采集个股新闻"""
    print("=" * 60)
    print("测试 1: 采集个股新闻（贵州茅台 600519）")
    print("=" * 60)
    
    with NewsCollector() as collector:
        result = collector.collect_stock_news("600519", "贵州茅台")
        
        print(f"\n采集结果：{result}")
        assert result['total'] > 0, "应该采集到新闻"
        
        # 查询新闻
        news_list = collector.get_stock_news("600519", days=7, limit=5)
        print(f"\n查询到 {len(news_list)} 条新闻")
        
        if news_list:
            print("\n最新 5 条新闻:")
            for i, news in enumerate(news_list[:5], 1):
                print(f"\n{i}. {news['title']}")
                print(f"   来源：{news['source']}")
                print(f"   时间：{news['publish_time']}")
                print(f"   关键词：{news['keywords']}")
        
        print("\n✅ 测试通过")
        return True


def test_collect_sector_news():
    """测试采集板块新闻"""
    print("\n" + "=" * 60)
    print("测试 2: 采集板块新闻（半导体）")
    print("=" * 60)
    
    with NewsCollector() as collector:
        result = collector.collect_sector_news("半导体")
        
        print(f"\n采集结果：{result}")
        
        # 查询新闻
        news_list = collector.get_sector_news("半导体", days=7, limit=5)
        print(f"\n查询到 {len(news_list)} 条新闻")
        
        if news_list:
            print("\n最新 5 条新闻:")
            for i, news in enumerate(news_list[:5], 1):
                print(f"\n{i}. {news['title']}")
                print(f"   来源：{news['source']}")
                print(f"   时间：{news['publish_time']}")
        
        print("\n✅ 测试通过")
        return True


def test_collect_market_news():
    """测试采集市场新闻"""
    print("\n" + "=" * 60)
    print("测试 3: 采集市场新闻")
    print("=" * 60)
    
    with NewsCollector() as collector:
        result = collector.collect_market_news()
        
        print(f"\n采集结果：{result}")
        
        # 查询新闻
        news_list = collector.get_market_news(days=7, limit=5)
        print(f"\n查询到 {len(news_list)} 条新闻")
        
        if news_list:
            print("\n最新 5 条新闻:")
            for i, news in enumerate(news_list[:5], 1):
                print(f"\n{i}. {news['title']}")
                print(f"   来源：{news['source']}")
                print(f"   时间：{news['publish_time']}")
        
        print("\n✅ 测试通过")
        return True


def test_batch_collect():
    """测试批量采集"""
    print("\n" + "=" * 60)
    print("测试 4: 批量采集股票新闻")
    print("=" * 60)
    
    stock_list = [
        ("600519", "贵州茅台"),
        ("300750", "宁德时代"),
        ("000858", "五粮液")
    ]
    
    with NewsCollector() as collector:
        result = collector.batch_collect_stocks(stock_list)
        
        print(f"\n批量采集结果：{result}")
        
        print("\n✅ 测试通过")
        return True


def test_stats():
    """测试统计功能"""
    print("\n" + "=" * 60)
    print("测试 5: 统计信息")
    print("=" * 60)
    
    with NewsCollector() as collector:
        stats = collector.get_stats()
        
        print(f"\n数据库统计:")
        print(f"  总新闻数：{stats['total_count']}")
        print(f"  今日新闻：{stats['today_count']}")
        
        print("\n✅ 测试通过")
        return True


def main():
    """主测试函数"""
    print("\n" + "📰" * 30)
    print("新闻采集模块 - 测试套件")
    print("📰" * 30 + "\n")
    
    tests = [
        ("采集个股新闻", test_collect_stock_news),
        ("采集板块新闻", test_collect_sector_news),
        ("采集市场新闻", test_collect_market_news),
        ("批量采集", test_batch_collect),
        ("统计信息", test_stats)
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"\n❌ {name} 测试失败：{e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    print(f"✅ 通过：{passed}")
    print(f"❌ 失败：{failed}")
    print(f"总计：{passed + failed}")
    
    if failed == 0:
        print("\n🎉 所有测试通过！")
    else:
        print(f"\n⚠️  有 {failed} 个测试失败")


if __name__ == "__main__":
    main()
