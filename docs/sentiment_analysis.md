# 情绪分析模块使用说明

## 📖 概述

情绪分析模块使用大语言模型对财经新闻进行情绪分析，为每条新闻提供：
- **情绪标签**：正面/中性/负面
- **情绪得分**：-1.0（极度负面）到 1.0（极度正面）
- **重要性得分**：0.0（不重要）到 1.0（极其重要）
- **关键词**：新闻核心关键词

## 🏗️ 架构设计

```
src/sentiment/
├── __init__.py          # 模块初始化
├── analyzer.py          # 情绪分析器核心逻辑
├── models.py            # 数据模型定义
└── llm_adapters/        # 大模型适配器
    ├── __init__.py
    ├── base.py          # 适配器基类
    └── siliconflow.py   # SiliconFlow 适配器

services/tasks/
└── sentiment_tasks.py   # Celery 异步任务

services/api/routes/
└── sentiment.py         # API 路由
```

## ⚙️ 配置

### 1. 获取 API 密钥

推荐使用 **SiliconFlow（硅基流动）**：

1. 访问 https://cloud.siliconflow.cn/account/ak
2. 注册/登录账号
3. 创建 API 密钥

### 2. 配置 API 密钥

**方式一：环境变量（推荐）**

```bash
export LLM_API_KEY='your-api-key-here'
```

**方式二：配置文件**

编辑 `config/config.yaml`：

```yaml
llm:
  provider: siliconflow
  api_key: "your-api-key-here"
  model: Qwen/Qwen2.5-7B-Instruct
```

### 3. 可选配置

```yaml
llm:
  provider: siliconflow          # 服务商
  api_key: "..."                 # API 密钥
  model: Qwen/Qwen2.5-7B-Instruct  # 模型名称
  temperature: 0.1               # 温度（越低越确定）
  max_tokens: 500                # 最大输出长度
```

## 🚀 使用方法

### 方法一：通过 API 调用

#### 1. 批量分析指定新闻

```bash
POST http://localhost:8188/api/sentiment/analyze
Content-Type: application/json

{
  "news_ids": [1, 2, 3, 4, 5],
  "batch_size": 10
}
```

响应：
```json
{
  "success": true,
  "message": "情绪分析任务已提交",
  "task_id": "abc123...",
  "total": 5
}
```

#### 2. 分析最近 N 小时的新闻

```bash
POST http://localhost:8188/api/sentiment/analyze/latest
Content-Type: application/json

{
  "hours": 24,
  "batch_size": 10,
  "news_type": "market"  // 可选：stock/sector/market
}
```

#### 3. 重试失败的分析

```bash
POST http://localhost:8188/api/sentiment/retry
Content-Type: application/json

{
  "limit": 100
}
```

#### 4. 获取情绪统计

```bash
GET http://localhost:8188/api/sentiment/stats?days=7&news_type=market
```

响应：
```json
{
  "total": 150,
  "by_label": {
    "正面": {"count": 80, "avg_sentiment_score": 0.65, "avg_importance_score": 0.72},
    "中性": {"count": 50, "avg_sentiment_score": 0.05, "avg_importance_score": 0.45},
    "负面": {"count": 20, "avg_sentiment_score": -0.58, "avg_importance_score": 0.68}
  },
  "overall_avg_sentiment": 0.32,
  "overall_avg_importance": 0.65,
  "period_days": 7
}
```

#### 5. 获取单条新闻的情绪分析

```bash
GET http://localhost:8188/api/sentiment/news/123
```

#### 6. 查询任务状态

```bash
GET http://localhost:8188/api/sentiment/task/status/{task_id}
```

### 方法二：通过 Celery 任务

```python
from services.tasks.sentiment_tasks import analyze_sentiment_task

# 批量分析
task = analyze_sentiment_task.delay(
    news_ids=[1, 2, 3, 4, 5],
    batch_size=10
)

# 查询结果
result = task.get()
print(result)
# {'success': True, 'total': 5, 'analyzed': 5, 'failed': 0}
```

### 方法三：直接使用分析器

```python
from src.sentiment.analyzer import SentimentAnalyzer
from config import get_config

# 创建分析器
config = get_config()
analyzer = SentimentAnalyzer.from_config({
    'provider': config.llm.provider,
    'api_key': config.llm.api_key,
    'model': config.llm.model
})

# 分析单条新闻
result = analyzer.analyze(news_item)
print(f"情绪标签：{result.sentiment_label}")
print(f"情绪得分：{result.sentiment_score}")
print(f"重要性得分：{result.importance_score}")

# 批量分析
results = analyzer.batch_analyze(news_items, batch_size=10)
```

## 🧪 测试

运行测试脚本：

```bash
# 确保设置了 API 密钥
export LLM_API_KEY='your-api-key-here'

# 运行测试
python test_sentiment.py
```

## 📊 数据库字段

情绪分析结果会保存到 `news` 表：

```sql
ALTER TABLE news ADD COLUMN sentiment_label TEXT;
ALTER TABLE news ADD COLUMN sentiment_score REAL;
ALTER TABLE news ADD COLUMN importance_score REAL;
ALTER TABLE news ADD COLUMN keywords TEXT;
```

字段说明：
- `sentiment_label`: 情绪标签（正面/中性/负面）
- `sentiment_score`: 情绪得分（-1.0 到 1.0）
- `importance_score`: 重要性得分（0.0 到 1.0）
- `keywords`: 关键词（逗号分隔）

## 💰 成本估算

以 SiliconFlow 的 Qwen2.5-7B-Instruct 为例：

- **价格**：约 ¥0.001 / 1K tokens
- **每条新闻消耗**：
  - 输入：约 500-1000 tokens（标题 + 内容）
  - 输出：约 100 tokens（JSON 结果）
  - 总计：约 600-1100 tokens
- **成本**：约 ¥0.0006 - ¥0.0011 / 条

**示例**：
- 1000 条新闻 ≈ ¥0.6 - ¥1.1
- 10000 条新闻 ≈ ¥6 - ¥11

## 🔧 扩展其他大模型

### 添加新适配器

1. 在 `src/sentiment/llm_adapters/` 创建新适配器：

```python
# deepseek_adapter.py
from .base import BaseLLMAdapter

class DeepSeekAdapter(BaseLLMAdapter):
    def _init_client(self):
        # 初始化客户端
        pass
    
    def chat(self, messages, **kwargs):
        # 实现聊天接口
        pass
```

2. 在 `analyzer.py` 中添加支持：

```python
if provider == 'deepseek':
    llm_adapter = DeepSeekAdapter(api_key=api_key, model=model)
```

## ⚠️ 注意事项

1. **API 密钥安全**
   - 不要将 API 密钥提交到版本控制
   - 使用环境变量管理密钥
   - 定期更换密钥

2. **请求频率**
   - 默认批量处理，每批 10 条
   - 避免短时间内大量请求
   - 注意 API 限额

3. **错误处理**
   - 分析失败会返回默认中性结果
   - 可以通过重试任务重新分析
   - 建议定期检查失败记录

4. **模型选择**
   - Qwen2.5-7B-Instruct：性价比高，适合大多数场景
   - Qwen2.5-14B-Instruct：更准确，成本略高
   - 可根据实际需求调整

## 📝 常见问题

### Q: 分析结果不准确怎么办？

A: 可以尝试：
1. 调整 `temperature` 参数（降低随机性）
2. 更换更大的模型（如 14B）
3. 优化 Prompt 模板

### Q: 如何批量分析历史新闻？

A: 使用 SQL 查询未分析的新闻 ID，然后调用批量分析接口：

```python
from src.storage.database import Database
from config import get_config

db = Database(get_config().paths.news_db)
news_items = db.session.query(News).filter(
    News.sentiment_label.is_(None)
).limit(1000).all()

news_ids = [news.id for news in news_items]
analyze_sentiment_task.delay(news_ids, batch_size=10)
```

### Q: 可以自定义情绪分类吗？

A: 可以修改 `SENTIMENT_PROMPT_TEMPLATE` 中的分类定义，但需要同时修改：
1. Prompt 模板
2. `SentimentResult` 模型的验证逻辑
3. 前端展示逻辑

## 📚 相关文档

- [SiliconFlow 文档](https://docs.siliconflow.cn/)
- [Celery 任务调度](docs/celery_worker_config.md)
- [API 路由说明](services/api/README.md)
