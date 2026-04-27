"""
测试三个工具的实现是否正确
"""
from src.agents.tools import MarketDataTool, NewsTool, NewsAPITool
from src.agents.react_agent import ReActAgent
import inspect

# 测试工具注册
class TestAgent(ReActAgent):
    name = 'test_agent'
    description = 'Test Agent'
    
    def _initialize(self):
        # 注册 MarketDataTool
        market_tool = MarketDataTool()
        self.register_tool_from_base_tool(market_tool)
        
        # 注册 NewsTool
        news_tool = NewsTool()
        self.register_tool_from_base_tool(news_tool)
        
        # 注册 NewsAPITool
        news_api_tool = NewsAPITool()
        self.register_tool_from_base_tool(news_api_tool)

test_agent = TestAgent()

print('='*80)
print('=== MarketDataTool 注册的工具 ===')
print('='*80)
market_tools = {k: v for k, v in test_agent._tools.items() if k.startswith('market_data_')}
for name, tool in sorted(market_tools.items()):
    print(f'\n工具名称: {name}')
    print(f'  描述: {tool.description}')
    print(f'  必填参数: {tool.parameters.get("required", [])}')
    print(f'  所有参数: {list(tool.parameters.get("properties", {}).keys())}')

print('\n' + '='*80)
print('=== NewsTool 注册的工具 ===')
print('='*80)
news_tools = {k: v for k, v in test_agent._tools.items() if k.startswith('news_') and not k.startswith('news_api_')}
for name, tool in sorted(news_tools.items()):
    print(f'\n工具名称: {name}')
    print(f'  描述: {tool.description}')
    print(f'  必填参数: {tool.parameters.get("required", [])}')
    print(f'  所有参数: {list(tool.parameters.get("properties", {}).keys())}')

print('\n' + '='*80)
print('=== NewsAPITool 注册的工具 ===')
print('='*80)
news_api_tools = {k: v for k, v in test_agent._tools.items() if k.startswith('news_api_')}
for name, tool in sorted(news_api_tools.items()):
    print(f'\n工具名称: {name}')
    print(f'  描述: {tool.description}')
    print(f'  必填参数: {tool.parameters.get("required", [])}')
    print(f'  所有参数: {list(tool.parameters.get("properties", {}).keys())}')

print('\n' + '='*80)
print('=== 工具总数 ===')
print('='*80)
print(f'总计: {len(test_agent._tools)} 个工具')
print(f'  - MarketDataTool: {len(market_tools)} 个')
print(f'  - NewsTool: {len(news_tools)} 个')
print(f'  - NewsAPITool: {len(news_api_tools)} 个')

# 验证方法签名是否正确
print('\n' + '='*80)
print('=== 方法签名验证 ===')
print('='*80)

print('\nMarketDataTool 公开方法:')
for method_name, method in inspect.getmembers(MarketDataTool(), predicate=inspect.ismethod):
    if not method_name.startswith('_') and method_name not in ['execute', 'validate_params', 'get_info', 'get_summary', 'name', 'description', 'parameters']:
        sig = inspect.signature(method)
        params = [p for p in sig.parameters.keys() if p != 'self']
        print(f'  - {method_name}({", ".join(params)})')

print('\nNewsTool 公开方法:')
for method_name, method in inspect.getmembers(NewsTool(), predicate=inspect.ismethod):
    if not method_name.startswith('_') and method_name not in ['execute', 'validate_params', 'get_info', 'get_summary', 'name', 'description', 'parameters']:
        sig = inspect.signature(method)
        params = [p for p in sig.parameters.keys() if p != 'self']
        print(f'  - {method_name}({", ".join(params)})')

print('\nNewsAPITool 公开方法:')
for method_name, method in inspect.getmembers(NewsAPITool(), predicate=inspect.ismethod):
    if not method_name.startswith('_') and method_name not in ['execute', 'validate_params', 'get_info', 'get_summary', 'get_latest_news', 'name', 'description', 'parameters']:
        sig = inspect.signature(method)
        params = [p for p in sig.parameters.keys() if p != 'self']
        print(f'  - {method_name}({", ".join(params)})')

print('\n✅ 所有工具验证完成！')
