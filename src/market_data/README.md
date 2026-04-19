# Market Data 模块

基于 AKShare 封装的股市数据模块，提供统一的数据访问接口和缓存机制。

## 模块结构

```
src/market_data/
├── __init__.py              # 模块入口
├── market_data.py           # 核心数据服务
├── stock.py                 # 股票对象封装
├── data_source.py           # 数据源管理
└── tests/                   # 测试文件目录
    ├── __init__.py
    └── test_market_data.py  # 数据服务测试
```

## 依赖安装

```bash
pip install -r requirements.txt
```

## API 示例

```python
from src.market_data import MarketData

# 创建实例（默认启用缓存）
md = MarketData()

# 获取股票价格
price = md.get_price("600519")
print(f"贵州茅台当前价格：{price}")

# 获取 K 线数据
kline = md.get_kline("600519", period="day", days=100)
print(kline.tail())

# 获取股票信息
info = md.get_stock_info("600519")
print(info)

# 使用 Stock 对象
stock = md.stock("600519")
quote = stock.quote()
kline = stock.kline(period="day")
```

## 数据源

默认使用同花顺（ths）数据源，支持：
- ✅ 行业板块行情数据
- ✅ 板块历史 K 线数据
- ✅ 板块基本信息

切换数据源：

```python
from src.market_data import DataSourceManager

ds = DataSourceManager(default_source="ths")
ds.set_source("em")  # 东方财富
ds.set_source("sina")  # 新浪财经
```
