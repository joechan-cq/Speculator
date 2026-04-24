"""
Market Data Tool Tests
测试 MarketDataTool 功能
"""

import sys
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.agents.tools import MarketDataTool
from src.agents.base_tool import ToolRegistry


def test_market_data_tool_basic():
    """测试 MarketDataTool 基本功能"""
    print("\n" + "="*60)
    print("测试 MarketDataTool 基本功能")
    print("="*60)
    
    # 创建工具实例
    tool = MarketDataTool(enable_cache=True)
    
    print(f"\n工具信息:")
    print(f"  名称：{tool.name}")
    print(f"  描述：{tool.description}")
    print(f"  已初始化：{tool.get_info()['initialized']}")
    
    # 测试获取实时行情
    print("\n" + "-"*60)
    print("测试 1: 获取实时行情")
    print("-"*60)
    
    result = tool.execute(action="quote", symbol="600519")
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        print(f"   股票名称：{result['name']}")
        print(f"   当前价格：{result['current_price']:.2f}")
        print(f"   涨跌幅：{result['change_percent']:.2f}%")
        print(f"   成交量：{result['volume']:.2f}")
        print(f"   成交额：{result['turnover']:.2f}")
    
    # 测试获取 K 线数据
    print("\n" + "-"*60)
    print("测试 2: 获取 K 线数据")
    print("-"*60)
    
    result = tool.execute(action="kline", symbol="600519", period="daily", days=10)
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        print(f"   数据条数：{result['count']}")
        print(f"   开始日期：{result['start_date']}")
        print(f"   结束日期：{result['end_date']}")
        
        if result['data']:
            latest = result['data'][-1]
            print(f"   最新收盘价：{latest['close']:.2f}")
    
    # 测试获取基本信息
    print("\n" + "-"*60)
    print("测试 3: 获取股票基本信息")
    print("-"*60)
    
    result = tool.execute(action="info", symbol="600519")
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        print(f"   股票名称：{result['name']}")
        print(f"   所属行业：{result['industry']}")
        print(f"   地区：{result['area']}")
        print(f"   市盈率：{result['pe_ratio']:.2f}")
        print(f"   市净率：{result['pb_ratio']:.2f}")
    
    # 测试批量获取行情
    print("\n" + "-"*60)
    print("测试 4: 批量获取行情")
    print("-"*60)
    
    result = tool.execute(
        action="batch_quote",
        symbols=["600519", "000858", "000568"]
    )
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        print(f"   成功数量：{result['count']}")
        for symbol, quote in result['quotes'].items():
            print(f"   {symbol}: {quote['current_price']:.2f} ({quote['change_percent']:.2f}%)")
    
    # 测试获取板块行情
    print("\n" + "-"*60)
    print("测试 5: 获取板块行情")
    print("-"*60)
    
    result = tool.execute(action="sector_quote", sector_name="白酒")
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        print(f"   板块名称：{result['sector_name']}")
        print(f"   最新价：{result['latest_price']:.2f}")
        print(f"   涨跌幅：{result['change_percent']:.2f}%")
        print(f"   上涨家数：{result['rise_count']}")
        print(f"   下跌家数：{result['fall_count']}")
    
    # 测试数据摘要
    print("\n" + "-"*60)
    print("测试 6: 获取数据摘要")
    print("-"*60)
    
    result = tool.get_summary(symbol="600519")
    
    if "error" in result:
        print(f"❌ 获取失败：{result['error']}")
    else:
        print(f"✅ 获取成功:")
        if 'quote' in result and 'name' in result['quote']:
            print(f"   股票名称：{result['quote']['name']}")
        if 'quote' in result and 'current_price' in result['quote']:
            print(f"   当前价格：{result['quote']['current_price']:.2f}")
        if 'info' in result and 'industry' in result['info']:
            print(f"   所属行业：{result['info']['industry']}")
        if 'kline_summary' in result:
            print(f"   K 线条数：{result['kline_summary']['count']}")
            print(f"   区间涨跌：{result['kline_summary']['price_change']:.2f}%")


def test_tool_registry():
    """测试工具注册表"""
    print("\n" + "="*60)
    print("测试工具注册表")
    print("="*60)
    
    # 获取注册表
    registry = ToolRegistry()
    
    # 注册工具
    print("\n注册 MarketDataTool...")
    tool = MarketDataTool()
    registry.register(tool)
    
    # 列出所有工具
    tools = registry.list_tools()
    print(f"✅ 已注册工具：{tools}")
    
    # 获取工具
    print("\n获取 MarketDataTool...")
    retrieved_tool = registry.get("market_data")
    if retrieved_tool:
        print(f"✅ 成功获取工具：{retrieved_tool}")
    else:
        print("❌ 获取工具失败")
    
    # 获取工具信息
    print("\n工具信息:")
    info = tool.get_info()
    print(f"  名称：{info['name']}")
    print(f"  描述：{info['description']}")
    print(f"  参数：{info['parameters']}")


def test_parameter_validation():
    """测试参数验证"""
    print("\n" + "="*60)
    print("测试参数验证")
    print("="*60)
    
    tool = MarketDataTool()
    
    # 测试有效参数
    print("\n测试有效参数:")
    valid_params = [
        {"action": "quote", "symbol": "600519"},
        {"action": "kline", "symbol": "600519", "period": "daily"},
        {"action": "info", "symbol": "600519"},
        {"action": "batch_quote", "symbols": ["600519"]},
        {"action": "sector_quote", "sector_name": "白酒"},
    ]
    
    for params in valid_params:
        is_valid = tool.validate_params(**params)
        status = "✅" if is_valid else "❌"
        print(f"  {status} {params['action']}: {'有效' if is_valid else '无效'}")
    
    # 测试无效参数
    print("\n测试无效参数:")
    invalid_params = [
        {"action": "invalid_action"},
        {"action": "quote"},  # 缺少 symbol
        {"action": "kline"},  # 缺少 symbol
        {"action": "batch_quote"},  # 缺少 symbols
    ]
    
    for params in invalid_params:
        is_valid = tool.validate_params(**params)
        status = "✅" if not is_valid else "❌"
        print(f"  {status} {params}: {'正确拒绝' if not is_valid else '错误接受'}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("MarketDataTool 功能测试")
    print("="*60)
    
    try:
        # 运行所有测试
        test_market_data_tool_basic()
        test_tool_registry()
        test_parameter_validation()
        
        print("\n" + "="*60)
        print("✅ 所有测试完成！")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误：{e}")
        import traceback
        traceback.print_exc()
