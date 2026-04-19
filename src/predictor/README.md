# K 线预测模块 (Predictor)

基于 Kronos 模型的金融 K 线预测模块。Kronos 是首个面向金融 K 线图的开源基础模型，已被 AAAI 2026 接收。

## 模块结构

```
src/predictor/
├── __init__.py              # 模块入口
├── kronos_predictor.py      # Kronos 预测器封装
├── models.py                # 预测结果数据模型
└── tests/                   # 测试文件目录
    ├── __init__.py
    ├── test_predictor.py    # 预测器测试
    └── test_predictor_simple.py  # 简化测试
```

## 依赖安装

```bash
pip install -r requirements_predictor.txt
```

主要依赖：
- torch >= 2.0.0
- transformers >= 4.30.0
- huggingface_hub >= 0.16.0
- pandas >= 2.0.0
- numpy >= 1.24.0

## API 示例

```python
from src.predictor import KlinePredictor
from src.market_data import MarketData

# 1. 获取历史 K 线数据
market_data = MarketData()
df = market_data.get_kline(code="600519", period="day", days=600)

# 2. 初始化预测器
predictor = KlinePredictor(model_name="NeoQuasar/Kronos-mini")

# 3. 预测未来 30 天
result = predictor.predict(df, pred_len=30)

# 4. 查看预测结果
print(f"预测数据量：{len(result.df)}")
print(f"最新预测：{result.get_latest_prediction()}")
print(result.df.head())
```

## 模型选择

- `NeoQuasar/Kronos-mini` - 4.1M 参数，速度最快（推荐）
- `NeoQuasar/Kronos-small` - 24.7M 参数
- `NeoQuasar/Kronos-base` - 102.3M 参数

## PredictionResult

预测结果包含：

```python
result.df              # 预测数据 DataFrame
result.stock_code      # 股票代码
result.stock_name      # 股票名称
result.model_name      # 模型名称
result.lookback        # 历史数据长度
result.pred_len        # 预测长度
result.start_time      # 预测起始时间
result.end_time        # 预测结束时间

# 获取最新预测
latest = result.get_latest_prediction()
```
