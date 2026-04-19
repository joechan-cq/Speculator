# Speculator - AI 股市量化交易平台

一个基于 AI 和自动化技术的股市量化交易平台，整合新闻情绪分析、K 线预测和自动化交易功能。

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone <项目地址>
cd Speculator
```

### 2. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 3. 克隆 Kronos 模型代码

```bash
git clone https://github.com/NEO-Quasar/Kronos.git Kronos
```

**注意**：Kronos 目录已被添加到 .gitignore，不会被提交到版本控制。

### 4. 安装 Kronos 模型依赖

```bash
pip install -r requirements_predictor.txt
```

### 5. 配置 Android 设备控制（可选）

如需使用自动化交易功能，需要安装 ADB 并配置 Android 设备：

**安装 ADB：**

- macOS: `brew install adb`
- Windows: 下载 [platform-tools](https://developer.android.com/studio/releases/platform-tools)
- Linux: `sudo apt install adb`

**配置设备：**

```bash
# 开启手机 USB 调试模式
# 连接手机到电脑
# 授权 USB 调试

# 查看设备
adb devices

# 无线连接（可选）
adb connect <设备 IP>:5555
```

### 5. 测试设备连接（可选）

如需使用自动化交易功能，测试 Android 设备连接：

```bash
python src/executor/mobile_control/test_connection.py
```

### 6. 开始使用

```python
# 获取股票数据
from src.market_data import MarketData

md = MarketData()
price = md.get_price("600519")
print(f"贵州茅台当前价格：{price}")

# K 线预测（需要先克隆 Kronos 并安装依赖）
from src.predictor import KlinePredictor

predictor = KlinePredictor()
# 使用模拟数据测试
result = predictor.predict_mock(pred_len=30)
print(result.df)
```

### 7. 配置（可选）

如需修改配置，编辑 `config/config.yaml` 文件：

```bash
# 编辑配置文件
vim config/config.yaml
```

配置项包括：数据库路径、日志级别、缓存设置、模型参数等。
详细说明请参考 [config/README.md](config/README.md)

## 📋 核心功能

1. **新闻采集与分析** - 定时收集经济金融新闻，使用大模型进行情绪分析
2. **K 线预测** - 基于 Kronos 模型的价格趋势预测
3. **市场数据服务** - 统一的股市数据获取接口
4. **自动化交易** - 通过 Android 设备控制实现交易操作
5. **系统监控** - 实时监控系统状态和日志
6. **Web 管理界面** - 可视化的系统管理和监控界面

## 🌐 Web 管理界面

### 启动服务

**1. 启动 Redis（必需）**

```bash
# macOS
brew services start redis

# Linux
sudo systemctl start redis
```

**2. 启动 API 服务**

```bash
python -m uvicorn src.services.api.app:app --reload --host 0.0.0.0 --port 8000
```

**3. 启动 Celery Worker**

```bash
celery -A src.services.celery_config worker --loglevel=info
```

**4. 启动前端（开发环境）**

```bash
cd frontend
npm install
npm run dev
```

访问：http://localhost:3000

### 功能特性

- ✅ **新闻采集管理** - 启动/停止采集、配置股票列表、查看实时状态
- ✅ **WebSocket 实时推送** - 服务状态自动更新
- ✅ **任务监控** - 查看任务执行进度和结果
- 🚧 **系统监控** - CPU、内存、任务队列监控（开发中）
- 🚧 **日志查看** - 实时日志流（开发中）

详细文档：[frontend/README.md](frontend/README.md)

## � 第三方资源

- **MYScrcpy** - Android 设备控制：https://github.com/me2sy/MYScrcpy
- **AKShare** - 中国金融市场数据：https://github.com/akfamily/akshare
- **Kronos** - K 线预测模型：https://www.zdoc.app/zh/shiyu-coder/Kronos

## 📚 模块文档

- [市场数据模块](src/market_data/README.md)
- [K 线预测模块](src/predictor/README.md)
- [新闻采集模块](src/collector/README.md)
- [系统监控模块](src/monitor/README.md)
- [移动控制模块](src/executor/mobile_control/README.md)
- [服务层模块](src/services/README.md)
- [前端管理界面](frontend/README.md)
- [项目结构说明](Struct.md)

## ⚠️ 免责声明

1. **投资风险**: 本项目仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。

2. **技术风险**: 
   - Android 设备控制存在一定风险，请确保了解相关风险
   - 自动化交易可能导致资金损失，请在模拟盘充分测试

3. **数据使用**: 请遵守数据源的使用条款和法律法规
