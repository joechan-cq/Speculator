# 快速启动指南

## 环境要求

| 依赖 | 版本 | 说明 |
|------|------|------|
| Python | 3.11+ | 后端运行环境 |
| Node.js | 18+ | 前端构建工具 |
| Redis | 6.0+ | Celery 消息队列 |

---

## 安装步骤

### 1. 安装 Redis

**macOS：**
```bash
brew install redis
brew services start redis
redis-cli ping  # 应返回 PONG
```

**Linux：**
```bash
sudo apt install redis-server
sudo systemctl start redis
```

**Windows：**
推荐使用 WSL2，或下载 [Redis for Windows](https://github.com/redis-windows/redis-windows/releases)。

---

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt

# 国内用户加速
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

### 3. 安装前端依赖

```bash
cd frontend
npm install

# 国内用户加速
npm config set registry https://registry.npmmirror.com
npm install
```

---

### 4. 克隆 Kronos 模型（可选，用于 K 线预测）

```bash
git clone https://github.com/shiyu-coder/Kronos.git
```

---

### 5. 配置 Android 设备（可选，用于自动化交易）

```bash
# macOS
brew install adb

# Linux
sudo apt install adb
```

手机开启 USB 调试 → 连接电脑 → 授权调试：
```bash
adb devices  # 应显示已连接设备
```

---

## 启动服务

### 推荐：一键启动脚本

```bash
# macOS / Linux
./scripts/start-all.sh

# Windows (PowerShell)
.\scripts\win-start-all.ps1
```

脚本会依次启动：Redis → Celery Worker → FastAPI → 前端开发服务器

Redis Server 需要手动启动，这里只是检查 Redis 是否运行。

### 手动启动（分终端）

```bash
# 终端 1：Celery Worker
celery -A services.celery_config worker --loglevel=info

# 终端 2：FastAPI
python -m uvicorn services.api.app:app --host 0.0.0.0 --port 8188

# 终端 3：前端
cd frontend && npm run dev
```

### 停止服务

```bash
# macOS / Linux
./scripts/stop-all.sh

# Windows
.\scripts\win-stop-all.ps1
```

---

## 访问地址

| 服务 | 地址 |
|------|------|
| 前端管理界面 | http://localhost:3088 |
| API 文档（Swagger） | http://localhost:8188/docs |
| Celery 监控（需另装） | http://localhost:5556 |

---

## 首次配置

1. 打开前端 → **系统设置** → 配置 LLM API（Key、Base URL、模型名）
2. 打开 **新闻任务管理** → 添加要监控的股票代码 → 启动采集
3. 打开 **Trading Agent 测试** → 连接 Android 设备 → 启动交易服务

详细配置项见 [config/README.md](config/README.md)。

---

## 常见问题

**Redis 连接失败**
```bash
# 检查 Redis 是否运行
redis-cli ping

# 检查端口配置
cat config/config.yaml | grep redis
```

**前端无法连接 API**
检查 `frontend/.env` 中的 `VITE_API_BASE_URL` 是否指向正确地址。如果没有该文件：
```bash
cd frontend && cp .env.example .env
```

**Celery Worker 启动报错**
确认 Redis 已运行，且 `requirements.txt` 已完整安装。

**ADB 设备未识别**
```bash
adb kill-server
adb start-server
adb devices
```
