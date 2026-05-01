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
