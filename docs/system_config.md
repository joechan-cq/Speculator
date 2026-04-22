# 系统配置管理使用说明

## 📖 概述

系统配置管理功能允许用户通过前端界面动态配置系统参数，无需手动编辑配置文件。当前支持大模型（LLM）配置，后续将扩展更多配置项。

## 🎯 功能特性

### 1. 大模型配置
- ✅ API 密钥管理（支持密码输入和掩码显示）
- ✅ 模型名称手动填写（支持任意兼容 OpenAI 格式的模型）
- ✅ API 基础 URL 配置（支持任意兼容 OpenAI 格式的 API 服务）
- ✅ 高级参数配置（温度、最大 Token 数等）
- ✅ 连接测试功能
- ✅ 配置保存和重新加载

### 2. 安全性
- API 密钥掩码显示（只显示前 8 位和后 4 位）
- 密码输入框支持显示/隐藏切换
- 配置文件自动备份

## 🚀 使用方法

### 前端配置（推荐）

1. **访问系统设置页面**
   - 导航到"系统设置"菜单
   - 默认显示"大模型配置"标签页

2. **配置大模型参数**
   
   | 参数 | 说明 | 必填 |
   |------|------|------|
   | API 密钥 | 服务商提供的 API 密钥 | ✅ |
   | 模型名称 | 手动输入模型名称 | ✅ |
   | API 基础 URL | API 服务地址 | ✅ |
   | 温度参数 | 控制输出随机性（0-1） | 否 |
   | 最大 Token 数 | 单次响应最大长度 | 否 |

3. **获取 API 密钥和配置**
   
   **推荐使用 SiliconFlow（硅基流动）：**
   - 访问：https://cloud.siliconflow.cn/account/ak
   - 注册/登录账号
   - 创建 API 密钥
   - API 基础 URL：`https://api.siliconflow.cn/v1`
   - 推荐模型：`Qwen/Qwen2.5-7B-Instruct`（性价比高）
   
   **其他兼容服务：**
   - DeepSeek: API 基础 URL `https://api.deepseek.com/v1`
   - OpenAI: API 基础 URL `https://api.openai.com/v1`

4. **保存配置**
   - 点击"保存配置"按钮
   - 系统会自动验证并保存
   - 保存成功后配置立即生效

5. **测试连接**
   - 点击"测试连接"按钮
   - 系统会调用大模型 API 验证配置
   - 显示测试结果

6. **重新加载配置**
   - 点击右上角"重新加载配置"按钮
   - 从配置文件重新加载所有配置
   - 用于多实例同步或配置文件手动修改后

### 后端 API

#### 1. 获取系统配置

```bash
GET http://localhost:8188/api/system/config
```

响应示例：
```json
{
  "success": true,
  "config": {
    "llm": {
      "provider": "siliconflow",
      "api_key": "",
      "model": "Qwen/Qwen2.5-7B-Instruct",
      "base_url": "",
      "temperature": 0.1,
      "max_tokens": 500,
      "api_key_masked": "未配置"
    }
  }
}
```

#### 2. 更新大模型配置

```bash
POST http://localhost:8188/api/system/config/llm
Content-Type: application/json

响应示例：
```json
{
  "success": true,
  "config": {
    "llm": {
      "api_key": "",
      "model": "Qwen/Qwen2.5-7B-Instruct",
      "base_url": "",
      "temperature": 0.1,
      "max_tokens": 500,
      "api_key_masked": "未配置"
    }
  }
}
```

#### 2. 更新大模型配置

```bash
POST http://localhost:8188/api/system/config/llm
Content-Type: application/json

{
  "api_key": "your-api-key-here",
  "model": "Qwen/Qwen2.5-7B-Instruct",
  "base_url": "https://api.siliconflow.cn/v1",
  "temperature": 0.1,
  "max_tokens": 500
}
```

响应示例：
```json
{
  "success": true,
  "message": "大模型配置已更新",
  "updated_fields": ["api_key", "model", "base_url", "temperature", "max_tokens"]
}
```

#### 3. 重新加载配置

```bash
POST http://localhost:8188/api/system/config/reload
```

响应示例：
```json
{
  "success": true,
  "message": "系统配置已重新加载"
}
```

## 🔧 测试

### 使用测试脚本

```bash
# 运行测试
python test_system_config.py
```

测试流程：
1. 获取当前配置
2. 更新配置（需要输入 API 密钥）
3. 重新加载配置
4. 验证配置已更新

### 手动测试

1. **启动后端服务**
   ```bash
   python -m uvicorn services.api.app:app --port 8188 --reload
   ```

2. **访问前端页面**
   - 打开浏览器访问：http://localhost:3088
   - 导航到"系统设置"

3. **验证功能**
   - 填写配置并保存
   - 查看配置文件是否更新
   - 测试连接是否成功

## 📁 配置文件

配置保存在 `config/config.yaml` 文件中：

```yaml
# ==================== 大模型配置（情绪分析） ====================
llm:
  provider: siliconflow
  api_key: "your-api-key-here"
  model: Qwen/Qwen2.5-7B-Instruct
  temperature: 0.1
  max_tokens: 500
```

### 配置备份

每次保存配置时，系统会自动创建备份文件：
- 原文件：`config/config.yaml`
- 备份文件：`config/config.yaml.bak`

如果新配置有问题，可以手动恢复备份文件。

## 🔐 安全建议

1. **API 密钥管理**
   - 不要将 API 密钥提交到版本控制
   - 定期更换 API 密钥
   - 限制 API 密钥的使用范围

2. **环境变量（可选）**
   
   虽然支持前端配置，但生产环境建议使用环境变量：
   
   ```bash
   export LLM_API_KEY='your-api-key-here'
   ```
   
   环境变量优先级高于配置文件。

3. **访问控制**
   - 生产环境应限制系统设置页面的访问
   - 建议添加身份验证

## ⚙️ 架构说明

### 后端

```
services/
├── api/routes/
│   └── system.py          # 系统配置 API 路由
├── services/
│   └── config_service.py  # 配置管理服务
```

### 前端

```
frontend/src/views/settings/
└── index.vue              # 系统设置页面
```

### 数据流

```
前端界面 → API 请求 → ConfigService → config.yaml
                ↓
            重新加载配置 → 全局配置对象
```

## 🐛 故障排查

### 问题 1：保存配置失败

**症状**：点击保存后提示错误

**排查步骤**：
1. 检查后端日志是否有错误信息
2. 验证配置文件是否有写权限
3. 检查配置文件格式是否正确（YAML）

**解决方案**：
```bash
# 检查文件权限
ls -l config/config.yaml

# 如有必要，修改权限
chmod 644 config/config.yaml
```

### 问题 2：配置不生效

**症状**：保存成功但情绪分析仍失败

**排查步骤**：
1. 检查是否点击了"重新加载配置"
2. 查看后端日志确认配置值
3. 验证 API 密钥是否有效

**解决方案**：
1. 点击"重新加载配置"按钮
2. 或重启后端服务

### 问题 3：API 密钥显示异常

**症状**：保存后显示的掩码不正确

**原因**：可能是配置文件格式问题

**解决方案**：
1. 检查 `config/config.yaml` 文件
2. 确保 `api_key` 字段是字符串类型
3. 重新保存配置

## 📝 注意事项

1. **配置热更新**
   - 保存配置后会自动重新加载
   - 无需重启服务
   - 但正在运行的任务可能仍使用旧配置

2. **并发修改**
   - 避免同时通过前端和手动编辑配置文件
   - 如手动修改了配置文件，请点击"重新加载配置"

3. **模型选择**
   - 不同模型的 Token 价格和速度不同
   - 建议先在测试环境验证
   - 关注 SiliconFlow 的模型更新

## 📚 相关文档

- [情绪分析模块](docs/sentiment_analysis.md)
- [SiliconFlow 文档](https://docs.siliconflow.cn/)
- [系统监控](docs/celery_worker_config.md)

## 🔄 后续计划

- [ ] 数据采集配置
- [ ] 预测模型配置
- [ ] 系统通知配置
- [ ] 用户权限管理
- [ ] 配置历史版本管理
- [ ] 配置导入/导出
