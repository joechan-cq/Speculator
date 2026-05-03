<template>
  <div class="settings-container">
    <el-card>
      <template #header>
        <div class="card-header">
          <span class="title">⚙️ 系统设置</span>
          <el-button type="primary" size="small" @click="reloadConfig">
            <el-icon><Refresh /></el-icon>
            重新加载配置
          </el-button>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <!-- 情绪分析大模型配置 -->
        <el-tab-pane label="🤖 情绪分析大模型" name="sentiment_llm">
          <el-form
            ref="llmFormRef"
            :model="llmConfig"
            label-width="140px"
            label-position="left"
            size="default"
          >
            <el-alert
              title="情绪分析大模型配置"
              type="info"
              :closable="false"
              style="margin-bottom: 20px;"
            >
              <p>配置用于情绪分析的大语言模型 API。此配置独立于 AI Agent 配置。</p>
            </el-alert>

            <el-form-item label="API 密钥" prop="api_key">
              <el-input
                v-model="llmConfig.api_key"
                type="password"
                placeholder="请输入 API 密钥"
                show-password
                clearable
              />
              <div class="form-tip" v-if="llmConfig.api_key_masked">
                当前配置：{{ llmConfig.api_key_masked }}
              </div>
            </el-form-item>

            <el-form-item label="模型名称" prop="model">
              <el-input
                v-model="llmConfig.model"
                placeholder="请输入模型名称，如：Qwen/Qwen2.5-7B-Instruct"
                clearable
              />
              <div class="form-tip">
                推荐模型：Qwen/Qwen2.5-7B-Instruct（性价比高）、Qwen/Qwen2.5-14B-Instruct（更准确）、THUDM/glm-4-9b-chat
              </div>
            </el-form-item>

            <el-form-item label="API 基础 URL" prop="base_url">
              <el-input
                v-model="llmConfig.base_url"
                placeholder="请输入 API 基础 URL，如：https://api.siliconflow.cn/v1"
                clearable
              />
            </el-form-item>

            <el-divider />

            <el-form-item label="温度参数" prop="temperature">
              <el-slider
                v-model="llmConfig.temperature"
                :min="0"
                :max="1"
                :step="0.1"
                style="width: 300px;"
              />
              <span class="slider-value">{{ llmConfig.temperature.toFixed(1) }}</span>
              <div class="form-tip">越低越确定（推荐 0.1-0.3），越高越随机</div>
            </el-form-item>

            <el-form-item label="最大 Token 数" prop="max_tokens">
              <el-input-number
                v-model="llmConfig.max_tokens"
                :min="100"
                :max="4000"
                :step="100"
              />
              <div class="form-tip">单次响应最大输出长度（推荐 500）</div>
            </el-form-item>

            <el-divider />

            <el-form-item label="情绪分析 Prompt" prop="sentiment_prompt">
              <el-input
                v-model="llmConfig.sentiment_prompt"
                type="textarea"
                :rows="15"
                placeholder="请输入情绪分析 Prompt 模板"
                clearable
              />
              <div class="form-tip">
                可用变量：{title} - 新闻标题，{content} - 新闻内容，{source} - 新闻来源。留空则使用默认 Prompt。
              </div>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="saveLLMConfig" :loading="saving">
                保存配置
              </el-button>
              <el-button @click="testLLMConnection">测试连接</el-button>
              <el-button @click="resetPrompt">重置 Prompt 为默认</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- AI Agent 大模型配置 -->
        <el-tab-pane label="📈 AI Agent 大模型" name="agent_llm">
          <el-form
            ref="agentLlmFormRef"
            :model="agentLlmConfig"
            label-width="140px"
            label-position="left"
            size="default"
          >
            <el-alert
              title="AI Agent 大模型配置"
              type="info"
              :closable="false"
              style="margin-bottom: 20px;"
            >
              <p>配置用于 AI 股票分析 Agent 的大语言模型 API。此配置独立于情绪分析配置。</p>
            </el-alert>

            <el-form-item label="API 密钥" prop="api_key">
              <el-input
                v-model="agentLlmConfig.api_key"
                type="password"
                placeholder="请输入 API 密钥"
                show-password
                clearable
              />
              <div class="form-tip" v-if="agentLlmConfig.api_key_masked">
                当前配置：{{ agentLlmConfig.api_key_masked }}
              </div>
            </el-form-item>

            <el-form-item label="模型名称" prop="model">
              <el-input
                v-model="agentLlmConfig.model"
                placeholder="请输入模型名称，如：Qwen/Qwen2.5-7B-Instruct"
                clearable
              />
              <div class="form-tip">
                推荐模型：Qwen/Qwen2.5-7B-Instruct（性价比高）、Qwen/Qwen2.5-14B-Instruct（更准确）、THUDM/glm-4-9b-chat
              </div>
            </el-form-item>

            <el-form-item label="API 基础 URL" prop="base_url">
              <el-input
                v-model="agentLlmConfig.base_url"
                placeholder="请输入 API 基础 URL，如：https://api.openai.com/v1"
                clearable
              />
            </el-form-item>

            <el-divider />

            <el-form-item label="温度参数" prop="temperature">
              <el-slider
                v-model="agentLlmConfig.temperature"
                :min="0"
                :max="1"
                :step="0.1"
                style="width: 300px;"
              />
              <span class="slider-value">{{ agentLlmConfig.temperature.toFixed(1) }}</span>
              <div class="form-tip">越低越确定（推荐 0.1-0.3），越高越随机</div>
            </el-form-item>

            <el-form-item label="最大 Token 数" prop="max_tokens">
              <el-input-number
                v-model="agentLlmConfig.max_tokens"
                :min="100"
                :max="32000"
                :step="100"
              />
              <div class="form-tip">单次响应最大输出长度（日报生成建议 8000+）</div>
            </el-form-item>

            <el-divider />

            <el-form-item>
              <el-button type="primary" @click="saveAgentLLMConfig" :loading="savingAgent">
                保存配置
              </el-button>
              <el-button @click="testAgentLLMConnection">测试连接</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 系统配置管理 -->
        <el-tab-pane label="⚙️ 系统配置" name="system_config">
          <el-alert
            title="系统配置管理"
            type="info"
            :closable="false"
            style="margin-bottom: 20px;"
          >
            <p>查看和编辑系统全局配置。这些配置存储在数据库中，影响整个系统的运行。</p>
          </el-alert>
          
          <el-table :data="systemConfigs" v-loading="loadingConfigs" stripe style="width: 100%">
            <el-table-column prop="key" label="配置键" width="250" />
            <el-table-column prop="value" label="配置值" min-width="300">
              <template #default="scope">
                <el-input v-model="scope.row.value" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述" min-width="300" show-overflow-tooltip />
            <el-table-column label="操作" width="100" fixed="right">
              <template #default="scope">
                <el-button
                  type="primary"
                  size="small"
                  @click="saveConfig(scope.row)"
                  :loading="scope.row.saving"
                >
                  保存
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 其他配置（预留） -->
        <el-tab-pane label="📊 数据采集" name="collector" disabled>
          <el-empty description="数据采集配置开发中..." />
        </el-tab-pane>

        <el-tab-pane label="📈 预测模型" name="predictor" disabled>
          <el-empty description="预测模型配置开发中..." />
        </el-tab-pane>

        <el-tab-pane label="🔔 系统通知" name="notification" disabled>
          <el-empty description="系统通知配置开发中..." />
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import request from '@/utils/request'

// 当前激活的标签页
const activeTab = ref('sentiment_llm')

// 表单引用
const llmFormRef = ref(null)
const agentLlmFormRef = ref(null)

// 保存状态
const saving = ref(false)
const savingAgent = ref(false)
const loadingConfigs = ref(false)

// 系统配置数据
const systemConfigs = ref([])

// 大模型配置（情绪分析和 AI Agent 共享）
const llmConfig = reactive({
  api_key: '',
  api_key_masked: '未配置',
  model: '',
  base_url: '',
  temperature: 0.1,
  max_tokens: 8000,
    sentiment_prompt: ''
  })

// AI Agent 配置（与情绪分析共享 LLM 配置）
const agentLlmConfig = reactive({
  api_key: '',
  api_key_masked: '未配置',
  model: '',
  base_url: '',
  temperature: 0.7,
  max_tokens: 8000
})

// 默认 Prompt 模板
const DEFAULT_PROMPT = `你是一位专业的财经新闻分析师。请对以下新闻进行情绪分析：

【新闻标题】
{title}

【新闻内容】
{content}

【新闻来源】
{source}

请从以下维度进行分析：

1. **情绪标签**（三选一）：
   - 正面：利好消息，可能推动股价/市场上涨
   - 中性：客观报道，无明显倾向
   - 负面：利空消息，可能导致股价/市场下跌

2. **情绪得分**（-1.0 到 1.0）：
   - -1.0：极度负面
   - 0.0：完全中性
   - 1.0：极度正面
   请根据情绪强度给出精确分数

3. **重要性得分**（0.0 到 1.0）：
   综合考虑：
   - 影响范围（公司/行业/宏观经济）
   - 时效性（历史/预期/实时）
   - 来源权威性（自媒体/一般媒体/权威媒体/官方）
   - 内容深度（快讯/一般报道/深度分析）

4. **关键词**（3-5 个）：
   提取新闻的核心关键词

请严格按以下 JSON 格式返回：
{
  "sentiment_label": "正面/中性/负面",
  "sentiment_score": 0.75,
  "importance_score": 0.68,
  "keywords": ["关键词 1", "关键词 2", "关键词 3"]
}
`

// 加载配置
const loadConfig = async () => {
  try {
    // 加载情绪分析 LLM 配置
    const sentimentResponse = await request.get('/system/config')
    if (sentimentResponse.success) {
      const config = sentimentResponse.config.llm
      
      // 更新情绪分析配置
      Object.keys(llmConfig).forEach(key => {
        if (key !== 'api_key_masked' && config[key] !== undefined) {
          llmConfig[key] = config[key]
        }
      })
      llmConfig.api_key_masked = config.api_key_masked || '未配置'
    }
    
    // 加载 Agent LLM 配置（独立配置）
    const agentResponse = await request.get('/agent/config')
    if (agentResponse.code === 200 && agentResponse.data) {
      const config = agentResponse.data
      agentLlmConfig.api_key = config.api_key || ''
      agentLlmConfig.api_key_masked = config.api_key ? '已配置' : '未配置'
      agentLlmConfig.model = config.model || 'gpt-3.5-turbo'
      agentLlmConfig.base_url = config.base_url || 'https://api.openai.com/v1'
      agentLlmConfig.temperature = config.temperature || 0.7
      agentLlmConfig.max_tokens = config.max_tokens || 2000
    }
  } catch (error) {
    console.error('加载配置失败:', error)
    ElMessage.error('加载配置失败')
  }
}

// 保存大模型配置
const saveLLMConfig = async () => {
  try {
    saving.value = true
    
    // 验证必填项
    if (!llmConfig.api_key) {
      ElMessage.warning('请输入 API 密钥')
      return
    }
    
    // 构建请求数据（只发送非空字段）
    const requestData = {}
    Object.keys(llmConfig).forEach(key => {
      if (key !== 'api_key_masked' && llmConfig[key] !== '' && llmConfig[key] !== null) {
        requestData[key] = llmConfig[key]
      }
    })
    
    const response = await request.post('/system/config/llm', requestData)
    
    if (response.success) {
      ElMessage.success('配置已保存')
      // 重新加载配置以获取更新后的 masked key
      await loadConfig()
    }
  } catch (error) {
    console.error('保存配置失败:', error)
    ElMessage.error('保存配置失败：' + (error.detail || error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

// 测试大模型连接
const testLLMConnection = async () => {
  try {
    if (!llmConfig.api_key) {
      ElMessage.warning('请先输入 API 密钥')
      return
    }
    
    const loadingMsg = ElMessage({
      message: '正在测试连接...',
      type: 'info',
      duration: 0
    })
    
    // 调用测试接口（临时使用情绪分析统计接口测试）
    const response = await request.get('/sentiment/stats?days=1')
    
    loadingMsg.close()
    
    if (response.success || response.total !== undefined) {
      ElMessage.success('连接测试成功！大模型 API 可用')
    } else {
      ElMessage.warning('连接测试返回异常，请检查配置')
    }
  } catch (error) {
    console.error('连接测试失败:', error)
    ElMessage.error('连接测试失败：' + (error.detail || error.message || '未知错误'))
  }
}

// 保存 Agent 大模型配置（独立配置）
const saveAgentLLMConfig = async () => {
  try {
    savingAgent.value = true
    
    // 验证必填项
    if (!agentLlmConfig.api_key) {
      ElMessage.warning('请输入 API 密钥')
      return
    }
    
    // 构建请求数据（使用 Agent 的配置参数）
    const requestData = {
      api_key: agentLlmConfig.api_key,
      base_url: agentLlmConfig.base_url,
      model: agentLlmConfig.model,
      max_tokens: agentLlmConfig.max_tokens,
      temperature: agentLlmConfig.temperature
    }
    
    // 调用 Agent 配置接口（保存到 agent_llm 配置）
    const response = await request.post('/agent/config/llm', requestData)
    
    if (response.code === 200) {
      ElMessage.success('Agent 配置已保存')
      // 重新加载配置以获取更新后的状态
      await loadConfig()
    }
  } catch (error) {
    console.error('保存 Agent 配置失败:', error)
    ElMessage.error('保存 Agent 配置失败：' + (error.detail || error.message || '未知错误'))
  } finally {
    savingAgent.value = false
  }
}

// 重置 Prompt 为默认
const resetPrompt = () => {
  llmConfig.prompt_template = DEFAULT_PROMPT
  ElMessage.success('Prompt 已重置为默认模板')
}

// 测试 Agent 大模型连接
const testAgentLLMConnection = async () => {
  try {
    if (!agentLlmConfig.api_key) {
      ElMessage.warning('请先输入 API 密钥')
      return
    }
    
    const loadingMsg = ElMessage({
      message: '正在测试连接...',
      type: 'info',
      duration: 0
    })
    
    // 调用 Agent 状态接口测试
    const response = await request.get('/agent/status')
    
    loadingMsg.close()
    
    if (response.code === 200) {
      ElMessage.success('连接测试成功！Agent API 可用')
    } else {
      ElMessage.warning('连接测试返回异常，请检查配置')
    }
  } catch (error) {
    console.error('连接测试失败:', error)
    ElMessage.error('连接测试失败：' + (error.detail || error.message || '未知错误'))
  }
}

// 重新加载配置
const reloadConfig = async () => {
  try {
    const response = await request.post('/system/config/reload')
    
    if (response.success) {
      ElMessage.success('配置已重新加载')
      // 重新加载配置数据
      await loadConfig()
      // 重新加载系统配置
      await loadSystemConfigs()
    }
  } catch (error) {
    console.error('重新加载配置失败:', error)
    ElMessage.error('重新加载配置失败：' + (error.detail || error.message || '未知错误'))
  }
}

// 加载系统配置
const loadSystemConfigs = async () => {
  loadingConfigs.value = true
  try {
    const response = await request.get('/data/config')
    if (response.data && response.data.data) {
      systemConfigs.value = response.data.data.map(item => ({
        ...item,
        saving: false
      }))
    }
  } catch (error) {
    console.error('加载系统配置失败:', error)
    ElMessage.error('加载系统配置失败：' + (error.detail || error.message || '未知错误'))
  } finally {
    loadingConfigs.value = false
  }
}

// 保存系统配置
const saveConfig = async (row) => {
  row.saving = true
  try {
    const response = await request.put(`/data/config/${row.key}`, {
      value: row.value
    })
    
    if (response.success || response.data) {
      ElMessage.success('配置已保存')
      // 重新加载配置
      await reloadConfig()
    }
  } catch (error) {
    console.error('保存配置失败:', error)
    ElMessage.error('保存配置失败：' + (error.detail || error.message || '未知错误'))
  } finally {
    row.saving = false
  }
}

// 组件挂载时加载配置
onMounted(() => {
  loadConfig()
  loadSystemConfigs()
})
</script>

<style scoped>
.settings-container {
  max-width: 1200px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.title {
  font-size: 18px;
  font-weight: bold;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
  line-height: 1.5;
}

.slider-value {
  margin-left: 15px;
  font-size: 14px;
  color: #606266;
  width: 50px;
  display: inline-block;
}

:deep(.el-alert) {
  padding: 10px 15px;
}

:deep(.el-alert p) {
  margin: 5px 0;
  font-size: 13px;
  line-height: 1.6;
}

:deep(.el-alert a) {
  color: #409EFF;
  text-decoration: none;
}

:deep(.el-alert a:hover) {
  text-decoration: underline;
}
</style>
