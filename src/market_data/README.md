# Market Data 模块

基于 AKShare 封装的股市数据模块，提供统一的数据访问接口和缓存机制。

## 模块结构

```
src/market_data/
├── __init__.py              # 模块入口
├── cache.py                 # 缓存管理
├── models.py                # 数据模型
├── financial_data.py        # 财务数据服务 ✅
├── industry_data.py         # 行业分析服务 ✅
├── valuation_data.py        # 估值分析服务 ✅
├── capital_flow.py          # 资金流向服务 ✅
├── market_overview.py       # 市场概览服务 ✅ 新增
└── tests/                   # 测试文件目录
    └── test_market_data.py
```

## 依赖安装

```bash
pip install akshare pandas numpy
```

## 功能概览

### 1️⃣ 基础行情数据

```python
from src.market_data import MarketData, Stock

md = MarketData()

# 获取股票价格
price = md.get_price("600519")

# 获取 K 线数据
kline = md.get_kline("600519", period="daily", days=100)

# 使用 Stock 对象
stock = md.stock("600519")
quote = stock.quote()
kline = stock.kline(period="day")
info = stock.info()
```

### 2️⃣ 财务数据服务 ✅ 新增

```python
from src.market_data import get_financial_service, get_financial_statements

service = get_financial_service()

# 获取三大财务报表
statements = get_financial_statements("600519", report_type="yearly")
balance_sheet = statements["balance_sheet"]
income_statement = statements["income_statement"]
cash_flow = statements["cash_flow"]

# 获取财务指标
indicators = service.get_financial_indicators("600519")

# 获取多年财务数据（用于趋势分析）
multi_year = service.get_multi_year_financials("600519", years=5)
growth_rates = multi_year["growth_rates"]  # 包含 CAGR
```

**支持的报表类型：**
- `report`: 按报告期（季报/年报）
- `yearly`: 按年度
- `quarterly`: 按单季度

**数据字段示例：**
- 资产负债表：货币资金、应收账款、总资产、总负债等（319 个字段）
- 利润表：营业收入、净利润、扣非净利润、ROE 等（203 个字段）
- 现金流量表：经营性现金流、投资性现金流、筹资性现金流等

### 3️⃣ 行业分析服务 ✅ 新增

```python
from src.market_data import get_industry_service, get_industry_info

service = get_industry_service()

# 获取行业列表
industry_list = service.get_industry_list("sw")  # 申万行业分类

# 获取行业综合信息
industry_data = get_industry_info("新能源")
quote = industry_data["quote"]  # 行业行情
constituents = industry_data["constituents"]  # 成分股
pe = industry_data["pe"]  # 行业 PE

# 获取行业 K 线
kline = service.get_industry_kline("银行", period="daily", days=100)

# 获取行业资金流
fund_flow = service.get_industry_fund_flow("医药")

# 股票所属行业
industry = service.get_stock_industry("600519")

# 股票在行业中的位置
position = service.analyze_industry_position("新能源", "600519")
```

**支持的功能：**
- 行业分类（申万/证监会）
- 行业实时行情
- 行业成分股
- 行业估值（PE/PB）
- 行业资金流
- 行业排行榜
- 行业 K 线数据

### 4️⃣ 估值分析服务 ✅ 新增

```python
from src.market_data import get_valuation_service, get_valuation, calculate_dcf

service = get_valuation_service()

# 获取估值指标
valuation = get_valuation("600519")
pe = valuation["pe"]
pb = valuation["pb"]
ps = valuation["ps"]

# 获取历史 PE 及分位点
pe_history = service.get_pe_history("600519", years=5)
pe_percentile = service.calculate_pe_percentile("600519", years=5)
# 返回：当前 PE、分位点、历史最小/最大/中位数

# 估值区间判断
valuation_range = service.get_valuation_range("600519")
# 返回：估值水平（低估/合理/高估）、建议操作

# DCF 估值
dcf_result = calculate_dcf(
    symbol="600519",
    free_cash_flow=500,  # 自由现金流（亿元）
    growth_rate=0.15,    # 预期增长率
    discount_rate=0.10,  # 折现率
    terminal_growth=0.03 # 永续增长率
)
enterprise_value = dcf_result["enterprise_value"]
value_per_share = dcf_result["value_per_share"]

# 格雷厄姆数
graham_number = service.calculate_graham_number("600519")
```

**支持的估值方法：**
- 相对估值：PE、PB、PS、PEG
- 历史分位点分析
- DCF（现金流折现）
- 格雷厄姆数

### 5️⃣ 资金流向服务 ✅ 新增

```python
from src.market_data import get_capital_flow_service, get_capital_flow

service = get_capital_flow_service()

# 综合分析资金流向
flow_analysis = get_capital_flow("600519")
main_force = flow_analysis["main_force"]  # 主力资金
northbound = flow_analysis["northbound"]  # 北向资金
institutional = flow_analysis["institutional"]  # 机构持股
signal = flow_analysis["overall_signal"]  # 综合信号

# 获取主力资金流
main_force_detail = service.get_main_force_flow("600519")

# 北向资金持股
northbound_holdings = service.get_northbound_flow("600519")

# 龙虎榜数据
dragon_tiger = service.get_dragon_tiger_list("600519")

# 机构持股
institutional_holdings = service.get_institutional_holdings("600519")

# 主力资金排行榜
rank = service.get_main_force_rank(period="10d")

# 行业资金流排行
industry_rank = service.get_industry_fund_flow_rank()
```

**支持的数据类型：**
- 个股资金流（主力/超大单/大单/中单/小单）
- 北向资金持股（沪深股通）
- 龙虎榜数据
- 机构持股
- 主力资金排行榜
- 行业/概念资金流

## 数据源说明

默认使用以下数据源（按优先级）：
1. **东方财富 (em)** - 数据最全面
2. **同花顺 (ths)** - 备用数据源
3. **新浪财经 (sina)** - 备用数据源

## 缓存机制

所有数据获取都支持缓存：

```python
# 使用缓存（默认）
price = md.get_price("600519", use_cache=True)

# 跳过缓存
price = md.get_price("600519", use_cache=False)

# 查看缓存统计
from src.market_data import get_cache_stats
stats = get_cache_stats()
print(stats)

# 清空缓存
from src.market_data import clear_cache
clear_cache()
```

**默认缓存时长：**
- 实时行情：60 秒
- K 线数据：300 秒
- 财务数据：7 天
- 行业数据：1 小时
- 估值数据：1 天

## 完整使用示例

```python
from src.market_data import (
    MarketData,
    get_financial_service,
    get_industry_service,
    get_valuation_service,
    get_capital_flow_service
)

# 创建服务实例
md = MarketData()
financial = get_financial_service()
industry = get_industry_service()
valuation = get_valuation_service()
capital_flow = get_capital_flow_service()

# 分析一只股票
symbol = "600519"  # 贵州茅台

# 1. 获取基本信息
info = md.get_stock_info(symbol)
print(f"股票名称：{info.name}")
print(f"所属行业：{info.industry}")

# 2. 获取财务数据
financials = financial.get_multi_year_financials(symbol, years=5)
revenue_cagr = financials["growth_rates"].get("revenue_cagr", 0)
print(f"营收 CAGR: {revenue_cagr:.2%}")

# 3. 获取估值
pe_percentile = valuation.calculate_pe_percentile(symbol, years=5)
print(f"当前 PE 分位点：{pe_percentile['percentile']:.1f}%")

# 4. 获取资金流
flow = capital_flow.analyze_capital_flow(symbol)
print(f"资金流信号：{flow['overall_signal']}")

# 5. 行业对比
industry_name = info.industry
industry_comparison = valuation.compare_with_industry(symbol, industry_name)
print(f"相对行业估值：{industry_comparison['pe_ratio']:.2f}倍")
```

## 错误处理

所有数据获取函数都有错误处理：
- 数据源失败时返回空 DataFrame 或空字典
- 日志记录详细错误信息
- 支持多数据源自动切换（K 线数据）

## 注意事项

1. **数据更新频率**：
   - 实时行情：交易时段实时更新
   - 财务数据：季报/年报发布后更新
   - 行业数据：交易日每小时更新

2. **数据单位**：
   - 金额：元（部分为万元/亿元，详见字段说明）
   - 数量：股
   - 比率：小数（如 0.15 表示 15%）

3. **API 限制**：
   - 避免频繁调用（建议间隔 >= 1 秒）
   - 批量数据获取建议使用缓存

## 新增功能：市场概览与日报支持 📊

### 市场概览服务

```python
from src.market_data import (
    get_market_overview,
    get_market_sentiment,
    get_global_indices,
    get_commodity_prices,
    get_exchange_rate
)

# 1. 获取完整市场概览
overview = get_market_overview()
print(f"市场情绪：{overview['market_sentiment']['sentiment']}")
print(f"上涨家数：{overview['market_sentiment']['rise_count']}")
print(f"北向资金：{overview['market_sentiment']['northbound_flow']:.2f}亿")

# 2. 获取市场情绪
sentiment = get_market_sentiment()
print(f"涨停家数：{sentiment['limit_up']}")
print(f"北向资金：{sentiment['northbound_flow']:.2f}亿")

# 3. 获取全球市场数据
global_idx = get_global_indices()
commodities = get_commodity_prices()
exchange_rate = get_exchange_rate()
```

### 行业与资金流分析

```python
from src.market_data import get_industry_service, get_capital_flow_service

industry = get_industry_service()

# 获取行业排行榜
rise_rank = industry.get_industry_rank(rank_type="rise")  # 涨幅榜
fall_rank = industry.get_industry_rank(rank_type="fall")  # 跌幅榜
fund_flow_rank = industry.get_industry_rank(rank_type="fund_flow")  # 资金流榜

# 获取行业资金流
flow = industry.get_industry_fund_flow("新能源")

capital_flow = get_capital_flow_service()

# 获取北向资金
northbound = capital_flow.get_northbound_flow_daily()

# 获取龙虎榜
dtb = capital_flow.get_dragon_tiger_list("600519")
```

### 工具方法（Agents/Tools）

在 `market_data_tool` 中新增了以下工具方法：

- `market_overview`: 市场概览数据
- `market_sentiment`: 市场情绪指标
- `sector_rank`: 板块排行榜（领涨/领跌/资金流）
- `main_force_flow`: 主力资金流向
- `northbound_flow`: 北向资金数据
- `dragon_tiger_list`: 龙虎榜数据
- `valuation`: 股票估值指标
- `financial_indicators`: 财务指标
- `global_indices`: 全球股指和大宗商品

## 测试

```bash
cd src/market_data/tests
python test_market_data.py
```
