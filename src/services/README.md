# Services Layer - 服务层

服务层是连接底层模块和上层前端的中间层，负责任务调度、状态管理和 API 提供。

## 📁 目录结构

```
src/services/
├── __init__.py                 # 包初始化
├── celery_config.py            # Celery 配置
├── api/                        # API 层
│   ├── __init__.py
│   ├── app.py                  # FastAPI 应用主入口
│   ├── routes/                 # 路由
│   │   ├── __init__.py
│   │   └── collector.py        # 新闻采集 API
│   └── websocket.py            # WebSocket 实时推送
├── services/                   # 服务层
│   ├── __init__.py
│   ├── base_service.py         # 服务基类
│   └── collector_service.py    # 新闻采集服务
└── tasks/                      # 任务层
    ├── __init__.py
    └── collector_tasks.py      # 新闻采集任务
```

## 🔧 依赖安装

### 1. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 2. 安装并启动 Redis

**macOS:**
```bash
brew install redis
brew services start redis
```

**Linux:**
```bash
sudo apt-get install redis-server
sudo systemctl start redis
```

**Windows:**
下载 Redis for Windows 或使用 WSL2

### 3. 验证 Redis 运行

```bash
redis-cli ping
# 应返回：PONG
```

## 🚀 启动服务

### 方式 1：直接运行 FastAPI

```bash
python -m src.services.api.app
```

或使用 uvicorn：

```bash
uvicorn src.services.api.app:app --reload --host 0.0.0.0 --port 8000
```

### 方式 2：使用启动脚本

```bash
# 启动 API 服务
python -m uvicorn src.services.api.app:app --reload

# 启动 Celery Worker（另开终端）
celery -A src.services.celery_config worker --loglevel=info

# 启动 Celery Beat 定时任务（另开终端）
celery -A src.services.celery_config beat --loglevel=info
```

### 方式 3：使用 Makefile（推荐）

```bash
# 启动所有服务
make start-all

# 单独启动 API
make start-api

# 单独启动 Worker
make start-worker
```

## 📡 API 使用示例

### 获取服务状态

```bash
curl http://localhost:8000/api/collector/status
```

### 启动新闻采集

```bash
curl -X POST http://localhost:8000/api/collector/start \
  -H "Content-Type: application/json" \
  -d '{"stock_codes": ["600519", "300750"], "immediate": true}'
```

### 停止新闻采集

```bash
curl -X POST http://localhost:8000/api/collector/stop
```

### 立即采集

```bash
curl -X POST http://localhost:8000/api/collector/collect-now \
  -H "Content-Type: application/json" \
  -d '{"stock_codes": ["600519"]}'
```

### 更新配置

```bash
curl -X PUT http://localhost:8000/api/collector/config \
  -H "Content-Type: application/json" \
  -d '{
    "batch_size": 20,
    "delay_between_requests": 2,
    "schedule_interval": 7200
  }'
```

## 🔌 WebSocket 连接

前端可以通过 WebSocket 实时接收服务状态更新：

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/status')

ws.onmessage = (event) => {
  const data = JSON.parse(event.data)
  console.log('收到状态更新:', data)
}

// 发送心跳
setInterval(() => {
  ws.send('ping')
}, 30000)
```

## 📊 访问 API 文档

FastAPI 自动生成交互式 API 文档：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📝 服务状态管理

每个服务都会将状态存储到 Redis 中：

```python
from src.services.services.collector_service import NewsCollectorService

service = NewsCollectorService()

# 获取状态
status = service.get_status()
print(status)

# 启动服务
result = service.start(
    stock_codes=['600519', '300750'],
    immediate=True
)

# 停止服务
result = service.stop()

# 更新配置
result = service.update_config(
    batch_size=20,
    delay_between_requests=2
)
```

## 🎯 添加新服务

### 1. 创建服务类

```python
# src/services/services/predictor_service.py
from .base_service import BaseService

class PredictorService(BaseService):
    def __init__(self):
        super().__init__('predictor')
    
    def start(self, **kwargs):
        # 实现启动逻辑
        pass
    
    def stop(self):
        # 实现停止逻辑
        pass
    
    def get_status(self):
        # 返回服务状态
        return self._get_status()
```

### 2. 创建任务

```python
# src/services/tasks/predictor_tasks.py
from celery import shared_task

@shared_task
def predict_kline(stock_code):
    # 实现预测任务
    pass
```

### 3. 创建 API 路由

```python
# src/services/api/routes/predictor.py
from fastapi import APIRouter

router = APIRouter(prefix="/predictor", tags=["K 线预测"])

@router.post("/start")
async def start_predictor():
    pass
```

### 4. 注册路由

```python
# src/services/api/app.py
from .routes.predictor import router as predictor_router

app.include_router(predictor_router, prefix="/api")
```

## ⚠️ 注意事项

1. **Redis 是必需的** - 服务状态和任务队列都依赖 Redis
2. **Celery Worker 需要单独运行** - API 服务不会自动执行任务
3. **端口占用** - 默认使用 8000 端口，如有冲突请修改
4. **生产环境** - 需要配置合适的 Worker 数量和 Redis 连接池

## 🐛 常见问题

### Q: Redis 连接失败

```
redis.exceptions.ConnectionError: Error connecting to localhost:6379
```

**解决**: 确保 Redis 服务已启动
```bash
# macOS
brew services start redis

# Linux
sudo systemctl start redis
```

### Q: Celery Worker 不执行任务

**解决**: 检查 Worker 是否正确启动
```bash
celery -A src.services.celery_config worker --loglevel=debug
```

### Q: WebSocket 连接断开

**解决**: 检查防火墙设置，确保 8000 端口开放
