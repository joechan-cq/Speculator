# Speculator - AI 股市量化交易平台

一个基于 AI 和自动化技术的股市量化交易平台，整合新闻情绪分析、K 线预测和自动化交易功能。

## 🚀 快速开始

**完整安装和运行指南，请参考：[QUICKSTART.md](QUICKSTART.md)**

### 简要步骤

```bash
# 1. 克隆项目
git clone <项目地址>
cd Speculator

# 2. 安装依赖
pip install -r requirements.txt

# 3. 克隆 Kronos 模型（可选，用于 K 线预测）
git clone https://github.com/shiyu-coder/Kronos.git

# 4. 启动 Web 管理界面（需要 Redis）
brew services start redis  # macOS

# 方式 1：一键启动所有服务（推荐）
./scripts/start-all.sh
```

访问：
- **前端**: http://localhost:3088
- **API 文档**: http://localhost:8188/docs

**详细步骤**：包括 Redis 安装、各服务启动、前端配置等，请查看 [QUICKSTART.md](QUICKSTART.md)

## 📋 核心功能

1. **新闻采集与分析** - 定时收集经济金融新闻，使用大模型进行情绪分析
2. **K 线预测** - 基于 Kronos 模型的价格趋势预测
3. **市场数据服务** - 统一的股市数据获取接口
4. **自动化交易** - 通过 Android 设备控制实现交易操作
5. **系统监控** - 实时监控系统状态和日志
6. **Web 管理界面** - 可视化的系统管理和监控界面
7. **系统配置管理** - 通过前端界面动态配置大模型等系统参数

### 功能演示

- ✅ **新闻采集管理** - 启动/停止采集、配置股票列表、查看实时状态
- ✅ **WebSocket 实时推送** - 服务状态自动更新
- ✅ **任务监控** - 查看任务执行进度和结果
- ✅ **系统配置** - 大模型 API 配置、热更新支持
- 🚧 **系统监控** - CPU、内存、任务队列监控（开发中）
- 🚧 **日志查看** - 实时日志流（开发中）

**使用方式**：启动服务后访问 http://localhost:3088

## � 第三方资源

- **MYScrcpy** - Android 设备控制：https://github.com/me2sy/MYScrcpy
- **AKShare** - 中国金融市场数据：https://github.com/akfamily/akshare
- **Kronos** - K 线预测模型：https://www.zdoc.app/zh/shiyu-coder/Kronos
- **DuckDuckGo MCP Server** - 网页搜索：https://github.com/nickclyde/duckduckgo-mcp-server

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
