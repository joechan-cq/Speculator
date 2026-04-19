#!/usr/bin/env python3
"""
新闻采集模块 - 使用示例
"""
import sys
sys.path.insert(0, '/Users/joechan/Desktop/Github/Speculator')

from src.collector import NewsCollector


def example_basic_usage():
    """基础使用示例"""
    print("=" * 60)
    print("示例 1: 基础使用")
    print("=" * 60)
    
    # 创建采集器
    collector = NewsCollector()
    
    # 采集贵州茅台新闻
    print("\n1. 采集贵州茅台 (600519) 新闻")
    result = collector.collect_stock_news("600519", "贵州茅台")
    print(f"   采集结果：{result}")
    
    # 采集半导体板块新闻
    print("\n2. 采集半导体板块新闻")
    result = collector.collect_sector_news("半导体")
    print(f"   采集结果：{result}")
    
    # 采集市场新闻
    print("\n3. 采集市场新闻")
    result = collector.collect_market_news()
    print(f"   采集结果：{result}")
    
    # 查询新闻
    print("\n4. 查询贵州茅台最近 7 天的新闻")
    news_list = collector.get_stock_news("600519", days=7, limit=5)
    for news in news_list[:5]:
        print(f"   - {news['title']}")
    
    # 查看统计
    print("\n5. 查看统计信息")
    stats = collector.get_stats()
    print(f"   总新闻数：{stats['total_count']}")
    print(f"   今日新闻：{stats['today_count']}")
    
    # 关闭连接
    collector.close()


def example_context_manager():
    """使用上下文管理器（推荐）"""
    print("\n" + "=" * 60)
    print("示例 2: 使用上下文管理器")
    print("=" * 60)
    
    # 自动管理数据库连接
    with NewsCollector() as collector:
        # 批量采集
        stock_list = [
            ("600519", "贵州茅台"),
            ("300750", "宁德时代"),
            ("000858", "五粮液")
        ]
        
        result = collector.batch_collect_stocks(stock_list)
        print(f"\n批量采集结果：{result}")


def example_query_news():
    """查询新闻示例"""
    print("\n" + "=" * 60)
    print("示例 3: 查询新闻")
    print("=" * 60)
    
    with NewsCollector() as collector:
        # 查询股票新闻
        print("\n1. 查询贵州茅台最近 3 天的新闻")
        news_list = collector.get_stock_news("600519", days=3, limit=10)
        for i, news in enumerate(news_list[:5], 1):
            print(f"   {i}. {news['title']}")
            print(f"      来源：{news['source']}")
            print(f"      时间：{news['publish_time']}")
        
        # 查询板块新闻
        print("\n2. 查询半导体板块最近 7 天的新闻")
        news_list = collector.get_sector_news("半导体", days=7, limit=5)
        for i, news in enumerate(news_list, 1):
            print(f"   {i}. {news['title']}")
        
        # 查询市场新闻
        print("\n3. 查询最近市场新闻")
        news_list = collector.get_market_news(days=1, limit=5)
        for i, news in enumerate(news_list, 1):
            print(f"   {i}. {news['title']}")


def main():
    """运行所有示例"""
    print("\n" + "📰" * 30)
    print("新闻采集模块 - 使用示例")
    print("📰" * 30 + "\n")
    
    try:
        example_basic_usage()
        example_context_manager()
        example_query_news()
        
        print("\n" + "=" * 60)
        print("✅ 所有示例运行完成！")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 运行失败：{e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
