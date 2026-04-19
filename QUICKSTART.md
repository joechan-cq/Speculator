# Speculator 快速启动指南

> 详细的安装、配置和运行指南

## 📋 目录

1. [前提条件](#前提条件)
2. [安装步骤](#安装步骤)
3. [启动服务](#启动服务)
4. [使用 Web 管理界面](#使用-web-管理界面)
5. [API 使用示例](#api-使用示例)
6. [常见问题](#常见问题)

---

## 📋 前提条件

### 1. 系统要求

- **Python**: 3.10 或更高版本
- **Node.js**: 18.x 或更高版本（用于前端）
- **Redis**: 6.0 或更高版本
- **操作系统**: macOS / Linux / Windows (WSL2)

### 2. 安装 Redis

**macOS:**
```bash
brew install redis
brew services start redis

# 验证运行
redis-cli ping
# 应返回：PONG
```

**Linux:**
```bash
sudo apt-get update
sudo apt-get install redis-server
sudo systemctl start redis
sudo systemctl enable redis

# 验证运行
redis-cli ping
```

**Windows:**
- 推荐使用 WSL2 安装 Linux 子系统
- 或下载 Redis for Windows: https://github.com/microsoftarchive/redis/releases

### 3. 安装 Node.js（前端必需）

**macOS:**
```bash
brew install node
node -v  # 应返回：v18.x.x 或更高
npm -v   # 应返回：9.x.x 或更高
```

**Linux:**
```bash
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs
```

**Windows:**
下载安装：https://nodejs.org/

---

## 🔧 安装步骤

### 步骤 1：克隆项目

```bash
git clone <项目地址>
cd Speculator
```

### 步骤 2：安装 Python 依赖

```bash
pip install -r requirements.txt
```

**如果安装失败，尝试：**
```bash
# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 步骤 3：克隆 Kronos 模型（可选）

如果需要使用 K 线预测功能：

```bash
git clone https://github.com/NEO-Quasar/Kronos.git Kronos
pip install -r requirements_predictor.txt
```

**注意**：Kronos 目录已被添加到 .gitignore

### 步骤 4：安装前端依赖

```bash
cd frontend
npm install

# 如果安装慢，使用淘宝镜像
npm config set registry https://registry.npmmirror.com
npm install
```

### 步骤 5：配置 Android 设备（可选）

如果需要使用自动化交易功能：

**安装 ADB：**
```bash
# macOS
brew install adb

# Linux
sudo apt install adb
```

**配置设备：**
1. 手机开启 USB 调试模式
2. 连接手机到电脑
3. 授权 USB 调试
4. 验证连接：
```bash
adb devices
```

---

## 🚀 启动服务

### 方式 1：使用启动脚本（推荐）

**启动后端服务：**
```bash
./scripts/start.sh
```

这会同时启动：
- Celery Worker（任务执行）
- FastAPI 服务（API 接口）

**另开终端启动前端：**
```bash
cd frontend
npm run dev
```

**访问地址：**
- 前端：http://localhost:3000
- API 文档：http://localhost:8000/docs

---

### 方式 2：手动启动各服务

**终端 1 - 启动 Redis（如果未运行）：**
```bash
brew services start redis  # macOS
# 或
sudo systemctl start redis  # Linux
```

**终端 2 - 启动 Celery Worker：**
```bash
celery -A src.services.celery_config worker --loglevel=info
```

**终端 3 - 启动 FastAPI：**
```bash
python -m uvicorn src.services.api.app:app --reload --host 0.0.0.0 --port 8000
```

**终端 4 - 启动前端（可选）：**
```bash
cd frontend
npm run dev
```

---

### 方式 3：使用 Docker（待实现）

```bash
# TODO: 创建 Docker Compose 配置
docker-compose up -d
```

---

## 🎯 使用 Web 管理界面

### 1. 访问新闻采集页面

打开浏览器访问：http://localhost:3000/collector

### 2. 启动新闻采集

1. 点击 **"启动采集"** 按钮
2. 输入股票代码（如：600519, 300750）
   - 可以直接输入代码回车
   - 也可以从下拉列表选择
3. 勾选 **"立即执行一次"**（可选）
4. 点击 **"确定"**

### 3. 查看实时状态

页面会实时显示：

- **运行时长**: 服务已运行的时间
- **采集次数**: 累计采集次数
- **采集新闻数**: 累计采集的新闻数量
- **错误次数**: 采集失败次数
- **监控股票列表**: 当前监控的股票

### 4. 立即采集

点击 **"立即采集"** 按钮，手动触发一次新闻采集

### 5. 配置参数

点击 **"配置"** 按钮，可以调整：

- **批量采集数量**: 每次采集的股票数量
- **请求间隔时间**: 避免触发反爬
- **最大重试次数**: 失败后重试次数
- **定时任务间隔**: 自动采集的间隔时间

### 6. 停止采集

点击 **"停止采集"** 按钮，停止定时任务

---

## 🔧 API 使用示例

### 获取服务状态

```bash
curl http://localhost:8000/api/collector/status
```

**返回示例：**
```json
{
  "service": "collector",
  "status": "running",
  "started_at": "2024-04-19T08:00:00",
  "last_run": "2024-04-19T10:00:00",
  "next_run": "2024-04-19T11:00:00",
  "total_runs": 15,
  "total_errors": 0,
  "stock_codes": ["600519", "300750"],
  "config": {
    "batch_size": 10,
    "delay_between_requests": 1
  }
}
```

### 启动采集

```bash
curl -X POST http://localhost:8000/api/collector/start \
  -H "Content-Type: application/json" \
  -d '{
    "stock_codes": ["600519", "300750"],
    "immediate": true
  }'
```

### 停止采集

```bash
curl -X POST http://localhost:8000/api/collector/stop
```

### 立即采集

```bash
curl -X POST http://localhost:8000/api/collector/collect-now \
  -H "Content-Type: application/json" \
  -d '{
    "stock_codes": ["600519"]
  }'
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

### 查看任务状态

```bash
curl http://localhost:8000/api/collector/task/<task_id>
```

---

## 📊 高级功能

### 查看 Celery 任务监控（可选）

**安装 Flower：**
```bash
pip install flower
```

**启动 Flower：**
```bash
celery -A src.services.celery_config flower --port=5555
```

**访问：** http://localhost:5555

**可以看到：**
- 任务执行队列
- Worker 状态
- 任务成功率
- 任务耗时统计
- 实时任务图表

### 使用启动脚本

```bash
# 启动所有服务
./scripts/start.sh

# 停止服务（Ctrl+C）
```

---

## 🛑 停止服务

### 使用启动脚本启动的

按 `Ctrl+C` 停止所有服务

### 手动启动的

```bash
# 停止 Celery Worker
pkill -f "celery.*worker"

# 停止 FastAPI
pkill -f "uvicorn"

# 停止前端
# 在运行 npm run dev 的终端按 Ctrl+C

# 停止 Redis（可选）
brew services stop redis  # macOS
# 或
sudo systemctl stop redis  # Linux
```

---

## ⚠️ 常见问题

### Q1: Redis 连接失败

**错误信息:**
```
redis.exceptions.ConnectionError: Error connecting to localhost:6379
```

**解决:**
```bash
# 检查 Redis 是否运行
redis-cli ping

# 如果没有返回 PONG，启动 Redis
brew services start redis  # macOS
# 或
sudo systemctl start redis  # Linux

# Windows 用户检查 Redis 服务是否运行
```

---

### Q2: 端口被占用

**错误信息:**
```
OSError: [Errno 48] Address already in use
```

**解决:**
```bash
# 查看占用 8000 端口的进程
lsof -i :8000

# 杀死进程
kill -9 <PID>

# 或者修改端口
python -m uvicorn src.services.api.app:app --reload --port 8001
```

---

### Q3: 前端页面空白

**检查:**
1. 后端 API 服务是否运行（http://localhost:8000）
2. 浏览器控制台是否有错误（F12 -> Console）
3. 网络请求是否成功（F12 -> Network）

**解决:**
```bash
# 重启前端
cd frontend
npm run dev

# 清除缓存
rm -rf node_modules package-lock.json
npm install
npm run dev
```

---

### Q4: Celery Worker 不执行任务

**检查:**
```bash
# 查看 Worker 日志
celery -A src.services.celery_config worker --loglevel=debug
```

**可能原因:**
- Redis 连接失败
- Worker 未正确启动
- 任务路由配置错误

**解决:**
```bash
# 重启 Worker
pkill -f "celery.*worker"
celery -A src.services.celery_config worker --loglevel=info
```

---

### Q5: npm install 失败

**错误信息:**
```
npm ERR! network timeout
```

**解决:**
```bash
# 使用淘宝镜像
npm config set registry https://registry.npmmirror.com
npm install
```

---

### Q6: Python 依赖安装失败

**错误信息:**
```
Could not find a version that satisfies the requirement
```

**解决:**
```bash
# 升级 pip
pip install --upgrade pip

# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 或使用 conda
conda create -n speculator python=3.10
conda activate speculator
pip install -r requirements.txt
```

---

## 📚 更多文档

- [服务层详细文档](src/services/README.md)
- [前端开发文档](frontend/README.md)
- [配置说明](config/README.md)
- [项目结构](Struct.md)
- [模块文档](README.md#模块文档)

---

## 🎉 下一步

系统已成功运行！你可以：

1. ✅ 使用 Web 界面管理新闻采集
2. 🚧 开发系统监控页面（CPU、内存、任务队列）
3. 🚧 开发日志查看页面（实时日志流）
4. 🚧 添加更多服务（K 线预测服务、情绪分析服务）
5. 🚧 集成策略层和交易执行

祝你使用愉快！🎊
