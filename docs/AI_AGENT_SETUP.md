# AI Agent 配置指南

## 📋 概述

AI 股票分析 Agent 已集成完成，现在支持使用 AI 进行智能股票分析。

## 🎯 功能特性

- ✅ **AI 智能分析** - 使用 LLM 生成专业分析报告
- ✅ **多种分析类型** - AI 分析/完整分析/K 线分析/基础分析
- ✅ **前端 UI** - 简洁易用的 Web 界面
- ✅ **灵活配置** - 支持多种 LLM 服务
- ✅ **本地保存** - API Key 保存在本地，安全可靠

## 🔧 配置步骤

### 通过系统设置配置（推荐）

1. **启动系统**
   ```bash
   # 确保后端服务已启动
   cd services
   python -m uvicorn api.app:app --reload --host 0.0.0.0 --port 8000
   
   # 确保前端已构建并启动
   cd frontend
   npm run dev
   ```

2. **访问系统设置页面**
   - 打开浏览器访问：http://localhost:5173
   - 点击左侧菜单的 **"系统设置"**

3. **配置 AI Agent**
   - 切换到 **" AI Agent 大模型"** 标签页
   - 填写以下信息：
     - **API Key**: 你的 LLM API Key
     - **模型名称**: 选择要使用的模型
     - **API 基础 URL**: LLM 服务的 API 地址
     - **最大 Token**: 控制生成长度（默认 2000）
     - **温度**: 控制随机性（0.7 为平衡值）
   - 点击 **"保存配置"**

4. **开始分析**
   - 点击左侧菜单的 **"AI 股票分析"**
   - 输入股票代码（如：600519）
   - 选择分析类型
   - 点击 **"开始分析"**

### 方法二：通过环境变量配置

1. **设置环境变量**
   ```bash
   # Linux/Mac
   export LLM_API_KEY="your-api-key-here"
   export LLM_BASE_URL="https://api.openai.com/v1"
   export LLM_MODEL="gpt-3.5-turbo"
   
   # Windows PowerShell
   $env:LLM_API_KEY="your-api-key-here"
   $env:LLM_BASE_URL="https://api.openai.com/v1"
   $env:LLM_MODEL="gpt-3.5-turbo"
   ```

2. **启动服务**
   ```bash
   cd services
   python -m uvicorn api.app:app --reload
   ```

## 📝 支持的 LLM 服务

### OpenAI

```
API 地址：https://api.openai.com/v1
模型：gpt-3.5-turbo, gpt-4
需要：OpenAI API Key
```

### Claude (Anthropic)

```
API 地址：https://api.anthropic.com/v1
模型：claude-3-sonnet, claude-3-haiku
需要：Anthropic API Key
```

### 本地部署（Ollama）

```
API 地址：http://localhost:11434/v1
模型：llama2, qwen 等
需要：安装 Ollama
```

### 其他兼容服务

任何兼容 OpenAI API 格式的服务都可以使用，如：
- FastAPI Chat
- vLLM
- LocalAI
- 等

## 🎨 分析类型说明

### 1. AI 智能分析（推荐）
- 使用 AI 生成专业分析报告
- 包含基本面和技术面分析
- 给出具体的投资建议
- 提示风险因素
- **耗时**: 5-15 秒
- **推荐度**: ⭐⭐⭐⭐⭐

### 2. 完整分析
- 规则式分析报告
- 包含行情、信息、K 线数据
- 简单的趋势判断
- **耗时**: 1-2 秒
- **推荐度**: ⭐⭐⭐

### 3. K 线分析
- 专注于技术分析
- 计算区间涨跌幅
- 判断趋势方向
- **耗时**: 1-2 秒
- **推荐度**: ⭐⭐⭐

### 4. 基础分析
- 最基础的行情和信息
- 快速查询
- **耗时**: <1 秒
- **推荐度**: ⭐⭐

## ⚙️ 配置参数说明

### API Key
- **说明**: LLM 服务的认证密钥
- **安全**: 仅保存在浏览器本地存储，不会上传到服务器
- **获取**: 从对应的 LLM 服务商获取

### API 地址
- **说明**: LLM 服务的 API 端点
- **默认**: https://api.openai.com/v1
- **注意**: 必须是兼容 OpenAI 格式的 API

### 模型
- **说明**: 要使用的具体模型
- **推荐**: 
  - 快速分析：gpt-3.5-turbo
  - 深度分析：gpt-4, claude-3-sonnet

### 最大 Token
- **说明**: AI 生成内容的最大长度
- **范围**: 500-4000
- **推荐**: 2000（适合大多数分析报告）

### 温度 (Temperature)
- **说明**: 控制生成内容的随机性
- **范围**: 0-2
- **推荐**: 
  - 0.3-0.5: 保守、确定性高
  - 0.7: 平衡（推荐）
  - 1.0-1.5: 更具创造性

## 🧪 测试示例

### 测试股票
- **贵州茅台**: 600519
- **五粮液**: 000858
- **泸州老窖**: 000568
- **中国平安**: 601318
- **招商银行**: 600036

### 测试步骤
1. 输入股票代码
2. 选择 "AI 智能分析"
3. 点击 "开始分析"
4. 查看 AI 生成的分析报告

## 📊 输出示例

### AI 分析报告

```
🤖 AI 智能分析报告

## 核心观点
贵州茅台作为白酒行业龙头，当前估值处于合理区间，技术面呈现上涨趋势。

## 基本面分析
- 估值水平：合理
  PE: 28.56，处于历史中位数附近
  PB: 8.92，略高于行业平均
  
## 技术面分析
- 近期走势：上涨趋势
  60 天区间涨幅：5.25%
  支撑位：1650 元
  压力位：1720 元
  
## 投资建议
- 短期：持有，关注 1720 元压力位突破情况
- 中期：可以逢低布局
- 操作策略：1650-1680 元区间可分批建仓

## 风险提示
1. 宏观经济波动风险
2. 行业政策变化风险
3. 市场竞争加剧风险

---
免责声明：以上分析仅供参考，不构成投资建议。股市有风险，投资需谨慎。
```

## 🔍 故障排查

### 问题 1: "LLM_API_KEY 未配置"
**解决**: 
- 访问 "系统设置" 页面
- 切换到 " AI Agent 大模型" 标签页
- 输入有效的 API Key
- 保存配置

### 问题 2: "API 请求失败 (401)"
**解决**:
- 检查 API Key 是否正确
- 确认 API Key 未过期
- 确认有足够的额度

### 问题 3: "请求超时"
**解决**:
- 检查网络连接
- 增加超时时间（修改 llm_client.py 中的 timeout 参数）
- 减少 max_tokens 值

### 问题 4: "分析失败：数据获取失败"
**解决**:
- 检查股票代码是否正确（6 位数字）
- 确认市场数据服务正常
- 检查 AKShare 数据源是否正常

## 💡 最佳实践

1. **首次使用**
   - 先用基础分析测试数据是否正常
   - 再用 AI 分析获取深度报告

2. **日常使用**
   - 使用 AI 智能分析获取全面观点
   - 结合 K 线分析验证技术面

3. **成本优化**
   - 使用 gpt-3.5-turbo 进行日常分析
   - 重要股票使用 gpt-4 深度分析

4. **安全提示**
   - 不要在公共电脑保存 API Key
   - 定期检查 API 使用额度
   - 避免频繁调用（控制成本）

## 📚 API 接口

### POST /api/agent/analyze
分析股票
```json
{
  "symbol": "600519",
  "analysis_type": "ai",
  "days": 60,
  "use_ai": true
}
```

### POST /api/agent/quick-query
快速查询
```
POST /api/agent/quick-query?symbol=600519&use_ai=true
```

### GET /api/agent/summary/{symbol}
获取摘要
```
GET /api/agent/summary/600519?use_ai=true
```

### POST /api/agent/config/llm
更新 LLM 配置
```json
{
  "api_key": "sk-xxx",
  "base_url": "https://api.openai.com/v1",
  "model": "gpt-3.5-turbo",
  "max_tokens": 2000,
  "temperature": 0.7
}
```

### GET /api/agent/status
获取 Agent 状态
```
GET /api/agent/status
```

## 🎓 技术架构

```
前端 (Vue.js)
  ↓ HTTP
后端 API (FastAPI)
  ↓
Agent Service
  ↓
StockAnalystAgent
  ↓
LLM Client
  ↓
LLM API (OpenAI/Claude/...)
```

## ✨ 总结

AI Agent 已经完全集成到系统中：
- ✅ **后端**: Agent + Service + API 路由
- ✅ **前端**: 完整的 UI 界面
- ✅ **配置**: 统一在系统设置中管理
- ✅ **文档**: 详细的使用说明

现在你可以在系统设置中配置 AI，然后在 AI 股票分析页面使用 AI 分析股票！🎉
