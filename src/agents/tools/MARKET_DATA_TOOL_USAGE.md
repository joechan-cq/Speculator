# MarketDataTool 使用文档

## 📋 概述

`MarketDataTool` 是股票分析 Agent 使用的第一个核心工具，提供全面的股市行情数据查询功能。

## 🎯 功能特性

- ✅ 实时行情查询
- ✅ K 线数据获取（支持多种周期）
- ✅ 股票基本信息查询
- ✅ 批量行情查询
- ✅ 板块行情查询
- ✅ 数据摘要接口
- ✅ 完善的错误处理
- ✅ 缓存支持

## 📦 安装与导入

```python
from src.agents.tools import MarketDataTool
```

## 🔧 使用方法

### 1. 创建工具实例

```python
# 启用缓存（默认）
tool = MarketDataTool(enable_cache=True)

# 禁用缓存
tool = MarketDataTool(enable_cache=False)
```

### 2. 获取实时行情

```python
result = tool.execute(action="quote", symbol="600519")

# 返回结果
{
    "symbol": "600519",
    "name": "贵州茅台",
    "current_price": 1688.50,
    "change_percent": 1.25,
    "change_amount": 20.85,
    "volume": 1234567,
    "turnover": 2087654321.00,
    "high": 1695.00,
    "low": 1680.00,
    "open": 1685.00,
    "prev_close": 1667.65,
    "timestamp": "2024-01-15T15:00:00"
}
```

### 3. 获取 K 线数据

```python
# 获取日线数据（最近 100 天）
result = tool.execute(
    action="kline",
    symbol="600519",
    period="daily",
    days=100
)

# 支持的周期
periods = [
    "minute",    # 1 分钟
    "5min",      # 5 分钟
    "15min",     # 15 分钟
    "30min",     # 30 分钟
    "60min",     # 60 分钟
    "daily",     # 日线
    "weekly",    # 周线
    "monthly"    # 月线
]

# 返回结果
{
    "symbol": "600519",
    "period": "daily",
    "data": [
        {
            "date": "2024-01-15",
            "open": 1685.00,
            "high": 1695.00,
            "low": 1680.00,
            "close": 1688.50,
            "volume": 1234567,
            "amount": 2087654321.00,
            "change": 20.85,
            "change_percent": 1.25
        },
        # ... 更多数据
    ],
    "count": 100,
    "start_date": "2023-09-01",
    "end_date": "2024-01-15"
}
```

### 4. 获取股票基本信息

```python
result = tool.execute(action="info", symbol="600519")

# 返回结果
{
    "symbol": "600519",
    "name": "贵州茅台",
    "industry": "白酒",
    "area": "贵州",
    "market": "上交所",
    "list_date": "2001-08-27",
    "total_shares": 125600.00,
    "circulating_shares": 125600.00,
    "pe_ratio": 28.56,
    "pb_ratio": 8.92
}
```

### 5. 批量获取行情

```python
result = tool.execute(
    action="batch_quote",
    symbols=["600519", "000858", "000568"]
)

# 返回结果
{
    "count": 3,
    "quotes": {
        "600519": {
            "symbol": "600519",
            "name": "贵州茅台",
            "current_price": 1688.50,
            "change_percent": 1.25,
            # ... 其他字段
        },
        "000858": {
            # ... 五粮液数据
        },
        "000568": {
            # ... 泸州老窖数据
        }
    }
}
```

### 6. 获取板块行情

```python
result = tool.execute(action="sector_quote", sector_name="白酒")

# 返回结果
{
    "sector_name": "白酒",
    "latest_price": 12345.67,
    "change_percent": 2.35,
    "change_amount": 282.45,
    "volume": 98765432,
    "turnover": 12345678901.00,
    "rise_count": 15,
    "fall_count": 5
}
```

### 7. 获取数据摘要（便捷方法）

```python
result = tool.get_summary(symbol="600519")

# 返回结果
{
    "symbol": "600519",
    "quote": {
        # 实时行情数据
    },
    "info": {
        # 基本信息
    },
    "kline_summary": {
        "count": 30,
        "start_date": "2023-12-01",
        "end_date": "2024-01-15",
        "latest_close": 1688.50,
        "price_change": 5.25  # 区间涨跌幅%
    }
}
```

## 📊 参数说明

### execute() 方法参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `action` | str | ✅ | 操作类型：quote/kline/info/batch_quote/sector_quote |
| `symbol` | str | ❌ | 股票代码（quote/kline/info 需要） |
| `period` | str | ❌ | K 线周期（kline 需要） |
| `days` | int | ❌ | 获取天数（kline 需要，默认 100） |
| `symbols` | List[str] | ❌ | 股票代码列表（batch_quote 需要） |
| `sector_name` | str | ❌ | 板块名称（sector_quote 需要） |
| `use_cache` | bool | ❌ | 是否使用缓存（默认 True） |

### period 参数可选值

| 值 | 说明 |
|-----|------|
| `minute` | 1 分钟 K 线 |
| `5min` | 5 分钟 K 线 |
| `15min` | 15 分钟 K 线 |
| `30min` | 30 分钟 K 线 |
| `60min` | 60 分钟 K 线 |
| `daily` | 日线 |
| `weekly` | 周线 |
| `monthly` | 月线 |

## 🔍 错误处理

所有方法都有错误处理，失败时返回包含 `error` 字段的字典：

```python
result = tool.execute(action="quote", symbol="INVALID")

if "error" in result:
    print(f"获取失败：{result['error']}")
else:
    print(f"获取成功：{result}")
```

## 💡 最佳实践

### 1. 使用缓存提高性能

```python
# 第一次调用使用缓存
result1 = tool.execute(action="quote", symbol="600519", use_cache=True)

# 需要最新数据时禁用缓存
result2 = tool.execute(action="quote", symbol="600519", use_cache=False)
```

### 2. 批量查询减少调用次数

```python
# 不推荐：多次单独调用
for symbol in ["600519", "000858", "000568"]:
    result = tool.execute(action="quote", symbol=symbol)

# 推荐：一次批量调用
result = tool.execute(
    action="batch_quote",
    symbols=["600519", "000858", "000568"]
)
```

### 3. 使用数据摘要快速获取概览

```python
# 一次性获取行情、信息、K 线概览
summary = tool.get_summary("600519")
```

### 4. 参数验证

```python
# 调用前可以先验证参数
if tool.validate_params(action="quote", symbol="600519"):
    result = tool.execute(action="quote", symbol="600519")
```

## 🧪 测试

运行测试：

```bash
cd src/agents/tests
python test_market_data_tool.py
```

## 📝 示例代码

### 完整示例：股票分析数据收集

```python
from src.agents.tools import MarketDataTool

# 创建工具
tool = MarketDataTool()

# 分析贵州茅台
symbol = "600519"

# 1. 获取实时行情
quote = tool.execute(action="quote", symbol=symbol)
print(f"当前价格：{quote['current_price']}")

# 2. 获取基本信息
info = tool.execute(action="info", symbol=symbol)
print(f"所属行业：{info['industry']}")

# 3. 获取 K 线（最近 60 天）
kline = tool.execute(action="kline", symbol=symbol, period="daily", days=60)
print(f"K 线数量：{kline['count']}")

# 4. 获取板块行情
sector_info = tool.execute(action="sector_quote", sector_name=info['industry'])
print(f"板块涨跌幅：{sector_info['change_percent']}%")

# 5. 批量获取同行业股票行情
# （假设我们知道白酒板块的其他股票）
peers = ["000858", "000568", "600809"]
peer_quotes = tool.execute(action="batch_quote", symbols=peers)
print(f"同行数量：{peer_quotes['count']}")
```

## 🚀 下一步

MarketDataTool 已完成，接下来可以开发：

1. **FinancialDataTool** - 财务数据工具
2. **NewsTool** - 新闻查询工具
3. **IndustryTool** - 行业分析工具
4. **ValuationTool** - 估值分析工具

所有 Tools 完成后，就可以开发 StockAnalystAgent 了！
