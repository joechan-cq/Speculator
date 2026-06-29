# 配置文件说明

## 📁 配置文件位置

```
config/
└── config.yaml    # 主配置文件
```

## 📋 配置项说明

### **database - 数据库配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `path` | `data/speculator.db` | 数据库文件路径（相对于项目根目录） |

### **logger - 日志配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `root_dir` | `logs` | 日志根目录 |
| `level` | `info` | 日志级别：debug/info/warning/error/critical |
| `log_to_file` | `true` | 是否记录到文件 |
| `log_to_console` | `true` | 是否输出到控制台 |
| `rotation.when` | `D` | 轮转周期：D=每天，H=每小时，W=每周，M=每月 |
| `rotation.interval` | `1` | 轮转间隔 |
| `rotation.backup_count` | `30` | 保留的日志文件数量 |

### **market_data - 市场数据配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `default_source` | `ths` | 默认数据源：ths=同花顺，em=东方财富，sina=新浪财经 |
| `cache.enabled` | `true` | 是否启用缓存 |
| `cache.dir` | `data/cache/market_data` | 缓存目录 |
| `cache.max_size` | `10000` | 最大缓存条目数 |
| `cache.persistence` | `true` | 是否启用持久化 |
| `cache.ttl.realtime_quote` | `60` | 实时行情缓存时长（秒） |
| `cache.ttl.kline_minute` | `30` | 分钟 K 线缓存时长（秒） |
| `cache.ttl.kline_day` | `300` | 日 K 线缓存时长（秒） |
| `cache.ttl.kline_week` | `600` | 周 K 线缓存时长（秒） |
| `cache.ttl.kline_month` | `600` | 月 K 线缓存时长（秒） |
| `cache.ttl.basic_info` | `86400` | 基本信息缓存时长（秒） |
| `cache.ttl.sector_list` | `3600` | 板块列表缓存时长（秒） |
| `cache.ttl.sector_constituents` | `1800` | 板块成分股缓存时长（秒） |
| `cache.ttl.financial_report` | `604800` | 财报数据缓存时长（秒） |
| `cache.ttl.default` | `300` | 默认缓存时长（秒） |

### **predictor - K 线预测配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `model_name` | `NeoQuasar/Kronos-small` | 模型名称（Hugging Face 路径） |
| `max_context` | `2048` | 最大上下文长度 |
| `default_pred_len` | `30` | 默认预测长度（天数） |
| `temperature` | `1.0` | 采样温度（越高越随机，越低越确定） |
| `top_p` | `0.9` | Nucleus sampling 概率 |

### **mobile_control - Android 设备控制配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `scrcpy.max_size` | `1080` | 最大尺寸（长边的最大像素） |
| `scrcpy.max_fps` | `25` | 最大帧率 |
| `scrcpy.bit_rate` | `2M` | 比特率 |
| `device.serial` | `null` | 设备序列号（null 表示自动检测） |
| `device.connect_timeout` | `10` | 连接超时时间（秒） |

### **collector - 新闻采集配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `batch_size` | `10` | 批量采集的股票数量 |
| `delay_between_requests` | `1` | 请求间隔时间（秒） |
| `max_retries` | `3` | 失败后最大重试次数 |

### **ports - 服务端口配置**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `frontend` | `3088` | Frontend 开发服务器端口 |
| `api` | `8188` | API Service 端口 |
| `flower` | `5556` | Flower 监控端口（Celery Web UI） |
| `redis` | `6379` | Redis 端口（固定，不建议修改） |

## 📦 前端环境变量配置

前端工程使用 `.env` 文件配置端口和 API 地址：

```
frontend/
├── .env              # 环境变量（不提交到 Git）
├── .env.example      # 环境变量示例
└── vite.config.js    # Vite 配置文件
```

### 环境变量说明

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `VITE_APP_PORT` | `3088` | 前端开发服务器端口 |
| `VITE_API_BASE_URL` | `http://localhost:8188` | API 服务地址 |
| `VITE_WS_BASE_URL` | `ws://localhost:8188` | WebSocket 服务地址 |

### 使用方式

1. 复制示例文件：
   ```bash
   cd frontend
   cp .env.example .env
   ```

2. 修改 `.env` 文件中的配置（如需要）

3. 启动前端开发服务器：
   ```bash
   npm run dev
   ```

## 🔧 使用方式

### 加载配置

```python
from config import Config

# 加载配置
config = Config()

# 访问配置
db_path = config.database.path
log_level = config.logger.level
model_name = config.predictor.model_name
```

### 修改配置

直接编辑 `config/config.yaml` 文件，然后重启程序即可。

## ⚠️ 注意事项

1. **路径配置**：所有路径都是相对于项目根目录的相对路径
2. **缓存目录**：缓存目录会自动创建，无需手动创建
3. **日志级别**：生产环境建议使用 `info` 或 `warning`，开发环境使用 `debug`
4. **数据源切换**：如果同花顺数据源不可用，可以切换到东方财富或新浪财经
