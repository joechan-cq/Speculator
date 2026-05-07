# 🔮 K 线预测模块使用说明

## 当前状态

### ✅ 已实现功能
1. **多周期支持**
   - 日线 (Daily) - 适合短线交易
   - 周线 (Weekly) - 适合中线趋势
   - 月线 (Monthly) - 适合长线投资

2. **预测参数**
   - 预测长度：1-100 条 K 线
   - 采样温度：0.1-2.0（控制随机性）
   - Top P：0.1-1.0（控制采样范围）
   - 历史天数：30-1000 天

3. **降级机制**
   - 优先使用 Kronos 真实模型
   - 模型加载失败时自动降级为模拟预测
   - 保证服务可用性

## 使用真实 Kronos 模型

### 方式一：修改代码（推荐）

编辑文件：`src/services/api/routes/predictor.py`

找到 `generate_kronos_prediction` 函数中的这一行：

```python
predictor = KlinePredictor(
    model_name="NeoQuasar/Kronos-mini",
    use_mock=False  # ← 已经是 False，使用真实模型
)
```

**确保 `use_mock=False`**，然后重启服务。

### 方式二：环境变量控制

修改代码添加环境变量支持：

```python
import os

use_mock = os.getenv("PREDICTOR_USE_MOCK", "false").lower() == "true"

predictor = KlinePredictor(
    model_name="NeoQuasar/Kronos-mini",
    use_mock=use_mock
)
```

然后启动服务时设置：
```bash
export PREDICTOR_USE_MOCK=false
./scripts/start-all.sh
```

## 安装 Kronos 模型依赖

### 1. 安装基础依赖

```bash
cd /Users/joechan/Desktop/Github/Speculator
pip install -r requirements_predictor.txt
```

### 2. 验证安装

```bash
python -c "import torch; print(f'PyTorch: {torch.__version__}')"
python -c "import transformers; print(f'Transformers: {transformers.__version__}')"
```

### 3. 测试 Kronos 模型

```bash
python src/predictor/tests/test_predictor_simple.py
```

## 模型下载

Kronos 模型会自动从 Hugging Face 下载：

- **模型**: NeoQuasar/Kronos-mini
- **分词器**: NeoQuasar/Kronos-Tokenizer-2k
- **大小**: 约 500MB - 2GB（首次启动会下载）

### 如果下载失败

可以手动下载模型到本地：

```bash
# 使用 huggingface-cli 下载
huggingface-cli download NeoQuasar/Kronos-mini --local-dir ./models/Kronos-mini
huggingface-cli download NeoQuasar/Kronos-Tokenizer-2k --local-dir ./models/Kronos-Tokenizer-2k
```

然后修改代码使用本地模型：

```python
predictor = KlinePredictor(
    model_name="./models/Kronos-mini",  # 使用本地路径
    use_mock=False
)
```

## 性能要求

### 最低配置
- CPU: 4 核心
- 内存：8GB
- 磁盘：5GB 可用空间

### 推荐配置
- CPU: 8 核心+
- 内存：16GB+
- GPU: NVIDIA GPU（支持 CUDA 加速）
- 磁盘：10GB+ SSD

## 预测时间

### CPU 模式
- 历史数据 365 天 + 预测 30 天：约 5-15 秒
- 历史数据 730 天 + 预测 60 天：约 10-30 秒

### GPU 模式（CUDA 加速）
- 历史数据 365 天 + 预测 30 天：约 1-3 秒
- 历史数据 730 天 + 预测 60 天：约 2-6 秒

## 常见问题

### Q1: 模型加载失败
**现象**: 控制台显示 "Kronos 模型导入失败"

**解决**:
1. 检查依赖是否安装：`pip list | grep torch`
2. 检查网络连接（需要访问 Hugging Face）
3. 使用模拟模式：`use_mock=True`

### Q2: 预测速度慢
**现象**: 预测一次需要很长时间

**解决**:
1. 减少历史数据天数（如从 1000 天减到 365 天）
2. 减少预测长度（如从 100 天减到 30 天）
3. 使用 GPU 加速（需要 NVIDIA GPU + CUDA）

### Q3: 预测结果不准确
**说明**: 
- Kronos 是基于深度学习的预测模型，不是 100% 准确
- 股票预测本身具有不确定性
- 建议结合其他技术指标和基本面分析
- **仅供学习和研究使用，不构成投资建议**

## API 使用示例

### 请求
```bash
curl -X POST http://localhost:8188/api/predictor/predict \
  -H "Content-Type: application/json" \
  -d '{
    "stock_code": "600519",
    "period": "daily",
    "pred_len": 30,
    "lookback_days": 365,
    "temperature": 1.0,
    "top_p": 0.9
  }'
```

### 响应
```json
{
  "success": true,
  "stock_code": "600519",
  "stock_name": "贵州茅台",
  "predict_time": "2026-04-21T18:30:00",
  "model_name": "Kronos-mini",
  "lookback": 365,
  "pred_len": 30,
  "historical_data": [...],
  "prediction_data": [...],
  "latest_prediction": {
    "date": "2026-05-21",
    "open": 1800.50,
    "high": 1820.30,
    "low": 1795.20,
    "close": 1810.75,
    "volume": 1234567,
    "is_prediction": true
  }
}
```

## 下一步优化

1. **模型优化**
   - [ ] 支持更多 Kronos 模型变体
   - [ ] 模型 ensemble（多模型投票）
   - [ ] 置信度评估

2. **功能增强**
   - [ ] 预测结果保存和历史对比
   - [ ] 技术指标分析（MACD, KDJ, RSI 等）
   - [ ] 支撑位/压力位自动识别

3. **性能优化**
   - [ ] GPU 加速支持
   - [ ] 模型缓存（避免重复加载）
   - [ ] 批量预测支持

---

**⚠️ 风险提示**: 股票预测具有不确定性，本工具仅供学习和研究使用，不构成投资建议。投资有风险，入市需谨慎。
