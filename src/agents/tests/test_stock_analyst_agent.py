"""
Stock Analyst Agent Tests
测试 StockAnalystAgent 功能
"""

import sys
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.agents.stock_analyst_agent import StockAnalystAgent
from src.agents import SimpleAgent, MarketDataTool


def test_stock_analyst_agent_basic():
    """测试 StockAnalystAgent 基本功能"""
    print("\n" + "="*60)
    print("测试 StockAnalystAgent 基本功能")
    print("="*60)
    
    # 创建 Agent
    agent = StockAnalystAgent(enable_cache=True)
    
    print(f"\nAgent 信息:")
    print(f"  名称：{agent.name}")
    print(f"  描述：{agent.description}")
    print(f"  已注册工具：{agent.list_tools()}")
    print(f"  已初始化：{agent.get_info()['initialized']}")
    
    # 测试基础分析
    print("\n" + "-"*60)
    print("测试 1: 基础分析 (basic)")
    print("-"*60)
    
    result = agent.execute(symbol="600519", analysis_type="basic")
    
    print(f"\n分析结果:")
    print(f"  股票代码：{result.symbol}")
    print(f"  分析类型：{result.analysis_type}")
    print(f"  是否有错误：{result.has_error()}")
    
    if result.errors:
        print(f"  错误信息：{result.get_error_message()}")
    
    print(f"\n分析报告:")
    print("-" * 50)
    print(result.report)
    print("-" * 50)
    
    # 测试 K 线分析
    print("\n" + "-"*60)
    print("测试 2: K 线分析 (kline)")
    print("-"*60)
    
    result = agent.execute(
        symbol="600519",
        analysis_type="kline",
        days=20,
        period="daily"
    )
    
    print(f"\n分析结果:")
    print(f"  股票代码：{result.symbol}")
    print(f"  分析类型：{result.analysis_type}")
    print(f"  数据天数：{result.data.get('kline', {}).get('count', 0)}")
    
    if result.data.get('kline_analysis'):
        kline_analysis = result.data['kline_analysis']
        print(f"  区间涨跌：{kline_analysis.get('price_change_percent', 0):.2f}%")
        print(f"  趋势判断：{kline_analysis.get('trend', 'unknown')}")
    
    print(f"\n分析报告:")
    print("-" * 50)
    print(result.report)
    print("-" * 50)
    
    # 测试完整分析
    print("\n" + "-"*60)
    print("测试 3: 完整分析 (full)")
    print("-"*60)
    
    result = agent.execute(symbol="600519", analysis_type="full", days=30)
    
    print(f"\n分析结果:")
    print(f"  股票代码：{result.symbol}")
    print(f"  分析类型：{result.analysis_type}")
    print(f"  是否有错误：{result.has_error()}")
    
    if result.data.get('kline_analysis'):
        kline_analysis = result.data['kline_analysis']
        print(f"  区间涨跌：{kline_analysis.get('price_change_percent', 0):.2f}%")
        print(f"  趋势判断：{kline_analysis.get('trend', 'unknown')}")
    
    print(f"\n完整分析报告:")
    print("=" * 60)
    print(result.report)
    print("=" * 60)
    
    # 测试便捷方法
    print("\n" + "-"*60)
    print("测试 4: 快速查询 (quick_query)")
    print("-"*60)
    
    result = agent.quick_query(symbol="000858")
    
    print(f"\n查询结果:")
    print(f"  股票代码：{result.symbol}")
    print(f"  分析类型：{result.analysis_type}")
    
    if result.data.get('quote'):
        quote = result.data['quote']
        print(f"  股票名称：{quote.get('name', 'N/A')}")
        print(f"  当前价格：{quote.get('current_price', 0):.2f}")
    
    # 测试获取摘要
    print("\n" + "-"*60)
    print("测试 5: 获取摘要 (get_summary)")
    print("-"*60)
    
    summary = agent.get_summary(symbol="000568")
    
    print("\n股票分析摘要:")
    print("=" * 60)
    print(summary)
    print("=" * 60)


def test_simple_agent():
    """测试 SimpleAgent"""
    print("\n" + "="*60)
    print("测试 SimpleAgent")
    print("="*60)
    
    # 创建 SimpleAgent
    agent = SimpleAgent()
    
    # 注册 MarketDataTool
    market_tool = MarketDataTool()
    agent.register_tool(market_tool)
    
    print(f"\nAgent 信息:")
    print(f"  名称：{agent.name}")
    print(f"  已注册工具：{agent.list_tools()}")
    
    # 测试工具调用
    print("\n" + "-"*60)
    print("测试：通过 SimpleAgent 调用 MarketDataTool")
    print("-"*60)
    
    result = agent.execute(
        tool_name="market_data",
        action="quote",
        symbol="600519"
    )
    
    if "error" in result:
        print(f"❌ 调用失败：{result['error']}")
    else:
        print(f"✅ 调用成功:")
        print(f"   股票名称：{result['name']}")
        print(f"   当前价格：{result['current_price']:.2f}")
        print(f"   涨跌幅：{result['change_percent']:.2f}%")


def test_error_handling():
    """测试错误处理"""
    print("\n" + "="*60)
    print("测试错误处理")
    print("="*60)
    
    agent = StockAnalystAgent()
    
    # 测试无效股票代码
    print("\n测试无效股票代码:")
    result = agent.execute(symbol="INVALID", analysis_type="basic")
    
    print(f"  是否有错误：{result.has_error()}")
    if result.errors:
        print(f"  错误信息：{result.get_error_message()}")
    
    # 测试空股票代码
    print("\n测试空股票代码:")
    try:
        result = agent.execute(symbol="", analysis_type="basic")
        print(f"  ❌ 应该抛出异常")
    except ValueError as e:
        print(f"  ✅ 正确抛出异常：{e}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("StockAnalystAgent 功能测试")
    print("="*60)
    
    try:
        # 运行所有测试
        test_stock_analyst_agent_basic()
        test_simple_agent()
        test_error_handling()
        
        print("\n" + "="*60)
        print("✅ 所有测试完成！")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误：{e}")
        import traceback
        traceback.print_exc()
