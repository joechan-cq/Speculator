# 新闻采集模块

## 模块结构

```
src/collector/
├── __init__.py              # 模块入口
├── collector.py             # 新闻采集器核心
├── storage.py               # 新闻存储操作
├── models.py                # 新闻数据模型
└── tests/                   # 测试文件目录
    ├── __init__.py
    └── test_collector.py    # 采集器测试
```

## 依赖安装

```bash
pip install -r requirements.txt
```

## API 示例

```python
from src.collector import NewsCollector

# 创建采集器
collector = NewsCollector()

# 采集个股新闻
collector.collect_stock_news("600519", "贵州茅台")

# 采集板块新闻
collector.collect_sector_news("半导体")

# 查询新闻
news_list = collector.get_stock_news("600519", days=7, limit=10)

# 关闭连接
collector.close()
```
