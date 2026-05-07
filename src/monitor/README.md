# 系统监控模块

系统监控模块提供统一的日志管理功能，支持日志轮转和多模块日志隔离。

## 模块结构

```
src/monitor/
├── __init__.py              # 模块入口
└── logger.py                # 日志配置
```

日志文件结构：

```
logs/
├── collector/
├── market_data/
├── predictor/
├── storage/
├── mobile_control/
└── system/
```

## 依赖安装

```bash
pip install -r requirements.txt
```

## API 示例

### 使用快捷 logger

```python
from src.monitor import collector_logger

collector_logger.info("采集开始")
collector_logger.warning("数据为空")
collector_logger.error("采集失败")
```

### 自定义 logger

```python
from src.monitor import get_logger

logger = get_logger('my_module', level='debug')

logger.debug("调试信息")
logger.info("一般信息")
logger.warning("警告信息")
logger.error("错误信息")
logger.critical("严重错误")
logger.exception("发生异常")
```

### 可用 logger

- `get_collector_logger()` - 新闻采集模块
- `get_market_data_logger()` - 行情数据模块
- `get_predictor_logger()` - K 线预测模块
- `get_storage_logger()` - 存储模块
- `get_mobile_control_logger()` - 移动端控制
- `get_system_logger()` - 系统日志
