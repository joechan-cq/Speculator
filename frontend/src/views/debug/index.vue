<template>
  <div class="debug-page">
    <el-card class="main-card">
      <template #header>
        <div class="header">
          <span class="title">LLM & Tool 调试台</span>
          <div class="header-actions">
            <el-button :icon="Refresh" @click="clearChat" :disabled="loading">
              清空对话
            </el-button>
            <el-button type="primary" :icon="Setting" @click="showSettings = true">
              设置
            </el-button>
          </div>
        </div>
      </template>

      <!-- 消息列表 -->
      <div class="chat-container" ref="chatContainerRef">
        <div v-if="messages.length === 0" class="empty-state">
          <el-empty description="发送消息开始对话" />
        </div>
        <div
          v-for="(msg, index) in messages"
          :key="index"
          :class="['message', msg.role]"
        >
          <div class="message-avatar">
            <el-icon v-if="msg.role === 'user'"><User /></el-icon>
            <el-icon v-else><Cpu /></el-icon>
          </div>
          <div class="message-content">
            <div v-if="msg.image" class="message-image">
              <el-image :src="msg.image" fit="contain" style="max-width: 300px; max-height: 200px; border-radius: 8px;" />
            </div>
            <div class="message-text" v-html="renderMarkdown(msg.content)"></div>
            <div v-if="msg.tool_calls && msg.tool_calls.length > 0" class="tool-calls">
              <div
                v-for="(tc, idx) in msg.tool_calls"
                :key="idx"
                class="tool-call-item"
              >
                <el-tag type="warning" size="small">{{ tc.tool }}</el-tag>
                <span class="tool-args">{{ tc.args }}</span>
              </div>
            </div>
            <div v-if="msg.tool_results && msg.tool_results.length > 0" class="tool-results">
              <div
                v-for="(tr, idx) in msg.tool_results"
                :key="idx"
                class="tool-result-item"
              >
                <el-tag :type="tr.success ? 'success' : 'danger'" size="small">
                  {{ tr.tool }}
                </el-tag>
                <!-- K 线预测结果特殊展示 -->
                <div v-if="isKlinePrediction(tr)" class="kline-prediction-card">
                  <div class="prediction-header">
                    <span class="stock-symbol">{{ tr.result.symbol }}</span>
                    <span class="prediction-period">{{ tr.result.period }} | 预测 {{ tr.result.pred_len }} 根 K 线</span>
                  </div>
                  <div class="prediction-metrics">
                    <div class="metric-item">
                      <span class="metric-label">最新预测价</span>
                      <span class="metric-value">{{ tr.result.latest_price }}</span>
                    </div>
                    <div class="metric-item">
                      <span class="metric-label">预测涨跌幅</span>
                      <span :class="['metric-value', tr.result.total_change >= 0 ? 'positive' : 'negative']">
                        {{ tr.result.total_change >= 0 ? '+' : '' }}{{ tr.result.total_change }}%
                      </span>
                    </div>
                    <div class="metric-item">
                      <span class="metric-label">趋势判断</span>
                      <el-tag :type="getTrendTagType(tr.result.trend)" size="small">
                        {{ tr.result.trend_desc }}
                      </el-tag>
                    </div>
                  </div>
                  <el-collapse class="prediction-details">
                    <el-collapse-item title="查看详细预测数据">
                      <el-table :data="tr.result.predictions" size="small" stripe max-height="300">
                        <el-table-column prop="date" label="日期" width="120" />
                        <el-table-column prop="open" label="开盘" width="80" />
                        <el-table-column prop="high" label="最高" width="80" />
                        <el-table-column prop="low" label="最低" width="80" />
                        <el-table-column prop="close" label="收盘" width="80" />
                        <el-table-column prop="volume" label="成交量" width="100" />
                      </el-table>
                    </el-collapse-item>
                  </el-collapse>
                </div>
                <!-- 其他工具结果原始展示 -->
                <pre v-else class="result-content">{{ tr.result }}</pre>
              </div>
            </div>
          </div>
        </div>
        <div v-if="loading" class="message assistant">
          <div class="message-avatar">
            <el-icon><Cpu /></el-icon>
          </div>
          <div class="message-content">
            <div class="message-text thinking">思考中...</div>
            <el-button 
              type="danger" 
              :icon="CircleClose" 
              size="small" 
              @click="stopChat"
              class="stop-button"
            >
              停止
            </el-button>
          </div>
        </div>
      </div>

      <!-- 图片预览 -->
      <div v-if="previewImage" class="image-preview">
        <el-image :src="previewImage" fit="contain" />
        <el-icon class="remove-image" @click="removeImage"><Close /></el-icon>
      </div>

      <!-- 输入框 -->
      <div class="input-area">
        <div class="input-wrapper">
          <el-upload
            class="image-upload"
            :auto-upload="false"
            :show-file-list="false"
            :on-change="handleImageSelect"
            accept="image/*"
          >
            <el-button :icon="Picture" circle :disabled="loading" />
          </el-upload>
          <el-input
            v-model="userInput"
            type="textarea"
            :rows="3"
            placeholder="输入消息... (Enter 换行，点击按钮发送)"
            :disabled="loading"
          />
        </div>
        <div class="input-actions">
          <span class="tool-info">
            已启用 {{ enabledTools.length }} 个工具
          </span>
          <el-button
            type="primary"
            @click="sendMessage"
            :loading="loading"
            :disabled="!userInput.trim() && !previewImage"
          >
            发送
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- 设置弹窗 -->
    <el-dialog
      v-model="showSettings"
      title="调试配置"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-form :model="settings" label-width="100px">
        <el-divider content-position="left">LLM 配置</el-divider>
        <el-form-item label="Base URL">
          <el-input v-model="settings.base_url" placeholder="如：https://api.siliconflow.cn/v1" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input
            v-model="settings.api_key"
            type="password"
            show-password
            placeholder="输入 API Key"
          />
        </el-form-item>
        <el-form-item label="模型">
          <el-input v-model="settings.model" placeholder="如：Qwen/Qwen2.5-7B-Instruct" />
        </el-form-item>
        <el-form-item label="Temperature">
          <el-slider v-model="settings.temperature" :min="0" :max="1" :step="0.1" show-input />
        </el-form-item>
        <el-form-item label="Max Tokens">
          <el-input-number v-model="settings.max_tokens" :min="100" :max="8000" :step="100" />
        </el-form-item>

        <el-divider content-position="left">工具选择</el-divider>
        <el-form-item label="启用工具">
          <div class="tools-flow">
            <el-checkbox
              v-for="tool in availableTools"
              :key="tool.name"
              :label="tool.name"
              v-model="tool.enabled"
              @change="updateEnabledTools"
              class="tool-checkbox"
            >
              {{ tool.label }}
            </el-checkbox>
          </div>
        </el-form-item>

        <el-divider content-position="left">MCP Server</el-divider>
        <el-form-item label="启用 MCP">
          <div class="tools-flow">
            <el-checkbox
              v-for="server in availableMcpServers"
              :key="server.name"
              :label="server.name"
              v-model="server.enabled"
              class="tool-checkbox"
            >
              {{ server.label }}
              <span class="tool-desc">{{ server.description }}</span>
            </el-checkbox>
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showSettings = false">取消</el-button>
        <el-button type="primary" @click="saveSettings">保存配置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Setting, User, Cpu, Picture, Close, Refresh, CircleClose } from '@element-plus/icons-vue'
import MarkdownIt from 'markdown-it'

const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
  breaks: true
})

const API_BASE = '/api'

const chatContainerRef = ref(null)
const showSettings = ref(false)
const loading = ref(false)
const userInput = ref('')
const messages = ref([])
const previewImage = ref(null)
const abortController = ref(null)

const availableTools = ref([])
const enabledTools = ref([])
const availableMcpServers = ref([])

const settings = reactive({
  base_url: '',
  api_key: '',
  model: 'Qwen/Qwen2.5-7B-Instruct',
  temperature: 0.1,
  max_tokens: 500
})

// 加载可用工具列表
const loadAvailableTools = async () => {
  try {
    const res = await fetch(`${API_BASE}/debug/tools`)
    const data = await res.json()
    if (data.code === 200) {
      availableTools.value = data.data.map(tool => ({
        ...tool,
        enabled: true  // 默认启用
      }))
    }
  } catch (e) {
    console.error('加载工具列表失败:', e)
  }
}

// 加载可用 MCP Server 列表
const loadAvailableMcpServers = async () => {
  try {
    const res = await fetch(`${API_BASE}/debug/mcp-servers`)
    const data = await res.json()
    if (data.code === 200) {
      availableMcpServers.value = data.data.map(server => ({
        ...server,
        enabled: true  // 默认启用
      }))
    }
  } catch (e) {
    console.error('加载 MCP Server 列表失败:', e)
  }
}

onMounted(async () => {
  await Promise.all([loadAvailableTools(), loadAvailableMcpServers()])
  await loadSettings()
})

const loadSettings = async () => {
  try {
    const saved = localStorage.getItem('debug_settings')
    if (saved) {
      const parsed = JSON.parse(saved)
      Object.assign(settings, parsed.settings || {})
      if (parsed.tool_states) {
        availableTools.value.forEach(tool => {
          if (parsed.tool_states.hasOwnProperty(tool.name)) {
            tool.enabled = parsed.tool_states[tool.name]
          }
        })
      }
      if (parsed.mcp_states) {
        availableMcpServers.value.forEach(server => {
          if (parsed.mcp_states.hasOwnProperty(server.name)) {
            server.enabled = parsed.mcp_states[server.name]
          }
        })
      }
      
      // 先更新已启用工具列表
      updateEnabledTools()
      
      // 同步配置到后端
      if (settings.api_key) {
        await syncConfigToBackend()
      }
    } else {
      // 没有保存的配置，使用默认值
      updateEnabledTools()
    }
  } catch (e) {
    console.error('加载配置失败:', e)
  }
}

const syncConfigToBackend = async () => {
  try {
    const enabledMcpServers = availableMcpServers.value
      .filter(s => s.enabled)
      .map(s => ({
        name: s.name,
        label: s.label,
        description: s.description,
        command: s.command,
        port: s.port,
        enabled: true
      }))
    
    await fetch(`${API_BASE}/debug/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        llm_config: {
          base_url: settings.base_url,
          api_key: settings.api_key,
          model: settings.model,
          temperature: settings.temperature,
          max_tokens: settings.max_tokens
        },
        enabled_tools: enabledTools.value,
        enabled_mcp_servers: enabledMcpServers
      })
    })
  } catch (e) {
    console.error('同步配置到后端失败:', e)
  }
}

const updateEnabledTools = () => {
  enabledTools.value = availableTools.value
    .filter(t => t.enabled)
    .map(t => t.name)
}

const saveSettings = async () => {
  try {
    const toolStates = {}
    availableTools.value.forEach(t => {
      toolStates[t.name] = t.enabled
    })
    
    const mcpStates = {}
    availableMcpServers.value.forEach(s => {
      mcpStates[s.name] = s.enabled
    })

    localStorage.setItem('debug_settings', JSON.stringify({
      settings: { ...settings },
      tool_states: toolStates,
      mcp_states: mcpStates
    }))

    await fetch(`${API_BASE}/debug/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        llm_config: {
          base_url: settings.base_url,
          api_key: settings.api_key,
          model: settings.model,
          temperature: settings.temperature,
          max_tokens: settings.max_tokens
        },
        enabled_tools: enabledTools.value,
        enabled_mcp_servers: availableMcpServers.value
          .filter(s => s.enabled)
          .map(s => ({
            name: s.name,
            label: s.label,
            description: s.description,
            command: s.command,
            port: s.port,
            enabled: true
          }))
      })
    })

    updateEnabledTools()
    showSettings.value = false
    ElMessage.success('配置已保存')
  } catch (e) {
    ElMessage.error('保存配置失败：' + e.message)
  }
}

const renderMarkdown = (text) => {
  if (!text) return ''
  return md.render(text)
}

const scrollToBottom = () => {
  nextTick(() => {
    if (chatContainerRef.value) {
      chatContainerRef.value.scrollTop = chatContainerRef.value.scrollHeight
    }
  })
}

const handleImageSelect = (file) => {
  const reader = new FileReader()
  reader.onload = (e) => {
    previewImage.value = e.target.result
  }
  reader.readAsDataURL(file.raw)
}

const removeImage = () => {
  previewImage.value = null
}

const clearChat = () => {
  messages.value = []
  previewImage.value = null
}

const buildConversationHistory = () => {
  const history = []
  for (const msg of messages.value) {
    if (msg.role === 'user') {
      if (msg.image) {
        history.push({
          role: 'user',
          content: [
            { type: 'image_url', image_url: { url: msg.image } },
            { type: 'text', text: msg.content || '请分析这张图片' }
          ]
        })
      } else {
        history.push({
          role: 'user',
          content: msg.content
        })
      }
    } else if (msg.role === 'assistant') {
      history.push({
        role: 'assistant',
        content: msg.content
      })
    }
  }
  return history
}

const sendMessage = async () => {
  const content = userInput.value.trim()
  const image = previewImage.value
  if ((!content && !image) || loading.value) return

  const userMsg = {
    role: 'user',
    content: content,
    image: image || null
  }
  messages.value.push(userMsg)
  userInput.value = ''
  previewImage.value = null
  loading.value = true
  scrollToBottom()

  abortController.value = new AbortController()

  try {
    const conversationHistory = buildConversationHistory()

    const response = await fetch(`${API_BASE}/debug/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: conversationHistory,
        enabled_tools: enabledTools.value
      }),
      signal: abortController.value.signal
    })

    if (!response.ok) {
      throw new Error('请求失败')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let assistantMsg = {
      role: 'assistant',
      content: '',
      tool_calls: [],
      tool_results: []
    }
    messages.value.push(assistantMsg)

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const text = decoder.decode(value, { stream: true })
      buffer += text
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6))
            handleStreamEvent(data, assistantMsg)
            scrollToBottom()
          } catch (e) {
            console.error('解析事件失败:', e)
          }
        }
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') {
      const lastMsg = messages.value[messages.value.length - 1]
      if (lastMsg.role === 'assistant' && !lastMsg.content) {
        lastMsg.content = '[已停止]'
      }
    } else {
      ElMessage.error('对话失败：' + e.message)
      messages.value.push({
        role: 'assistant',
        content: `错误：${e.message}`,
        tool_calls: [],
        tool_results: []
      })
    }
  } finally {
    loading.value = false
    abortController.value = null
    scrollToBottom()
  }
}

const stopChat = () => {
  if (abortController.value) {
    abortController.value.abort()
  }
}

const handleStreamEvent = (event, assistantMsg) => {
  const lastMsg = messages.value[messages.value.length - 1]

  if (event.type === 'content') {
    lastMsg.content += event.delta
  } else if (event.type === 'tool_call') {
    lastMsg.tool_calls.push({
      tool: event.tool,
      args: JSON.stringify(event.arguments)
    })
  } else if (event.type === 'tool_result') {
    let resultData = event.success ? JSON.stringify(event.result, null, 2) : event.error
    // 如果是 K 线预测结果，解析为对象方便前端展示
    if (event.success && event.tool === 'kline_predictor') {
      try {
        resultData = typeof event.result === 'string' ? JSON.parse(event.result) : event.result
      } catch (e) {
        console.error('解析 K 线预测结果失败:', e)
      }
    }
    lastMsg.tool_results.push({
      tool: event.tool,
      success: event.success,
      result: resultData
    })
  } else if (event.type === 'error') {
    lastMsg.content += `\n\n[错误] ${event.message}`
  }
}

// 判断是否为 K 线预测结果
const isKlinePrediction = (tr) => {
  return tr.tool === 'kline_predictor' && tr.result && typeof tr.result === 'object' && tr.result.predictions
}

// 获取趋势标签类型
const getTrendTagType = (trend) => {
  const typeMap = {
    'strong_bullish': 'success',
    'bullish': 'success',
    'neutral': 'info',
    'bearish': 'danger',
    'strong_bearish': 'danger'
  }
  return typeMap[trend] || 'info'
}
</script>

<style scoped lang="scss">
.debug-page {
  height: calc(100vh - 120px);
  display: flex;
  flex-direction: column;

  .main-card {
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;

    :deep(.el-card__header) {
      padding: 15px 20px;
    }

    :deep(.el-card__body) {
      flex: 1;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      padding: 0;
    }
  }

  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    .title {
      font-size: 18px;
      font-weight: bold;
    }

    .header-actions {
      display: flex;
      gap: 10px;
    }
  }

  .chat-container {
    flex: 1;
    overflow-y: auto;
    padding: 20px;

    .empty-state {
      display: flex;
      justify-content: center;
      align-items: center;
      height: 100%;
    }

    .message {
      display: flex;
      margin-bottom: 20px;
      gap: 12px;

      &.user {
        flex-direction: row-reverse;

        .message-content {
          background-color: #409EFF;
          color: #fff;
          border-radius: 12px 2px 12px 12px;
        }
      }

      &.assistant {
        .message-content {
          background-color: #f5f7fa;
          border-radius: 2px 12px 12px 12px;
        }
      }
    }

    .message-avatar {
      width: 36px;
      height: 36px;
      border-radius: 50%;
      background-color: #e4e7ed;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;

      .el-icon {
        font-size: 20px;
        color: #606266;
      }
    }

    .message-content {
      max-width: 70%;
      padding: 12px 16px;
      line-height: 1.6;
      position: relative;

      .message-image {
        margin-bottom: 8px;
      }

      .message-text {
        word-break: break-word;

        &.thinking {
          color: #909399;
          font-style: italic;
        }
      }

      .stop-button {
        margin-top: 8px;
      }

      .tool-calls {
        margin-top: 10px;
        border-top: 1px solid #ebeef5;
        padding-top: 10px;

        .tool-call-item {
          margin-bottom: 6px;
          display: flex;
          align-items: center;
          gap: 8px;

          .tool-args {
            font-size: 12px;
            color: #909399;
            font-family: monospace;
          }
        }
      }

      .tool-results {
        margin-top: 10px;

        .tool-result-item {
          margin-bottom: 10px;

          .result-content {
            margin-top: 6px;
            padding: 8px;
            background-color: #fff;
            border: 1px solid #ebeef5;
            border-radius: 4px;
            font-size: 12px;
            max-height: 200px;
            overflow: auto;
            white-space: pre-wrap;
            word-break: break-all;
          }

          .kline-prediction-card {
            margin-top: 8px;
            padding: 12px;
            background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);
            border-radius: 8px;
            border: 1px solid #dcdfe6;

            .prediction-header {
              display: flex;
              justify-content: space-between;
              align-items: center;
              margin-bottom: 12px;
              padding-bottom: 8px;
              border-bottom: 1px solid #e4e7ed;

              .stock-symbol {
                font-size: 16px;
                font-weight: bold;
                color: #303133;
              }

              .prediction-period {
                font-size: 12px;
                color: #909399;
              }
            }

            .prediction-metrics {
              display: flex;
              gap: 20px;
              margin-bottom: 12px;

              .metric-item {
                display: flex;
                flex-direction: column;
                align-items: center;

                .metric-label {
                  font-size: 12px;
                  color: #909399;
                  margin-bottom: 4px;
                }

                .metric-value {
                  font-size: 16px;
                  font-weight: bold;

                  &.positive {
                    color: #67c23a;
                  }

                  &.negative {
                    color: #f56c6c;
                  }
                }
              }
            }

            .prediction-details {
              :deep(.el-collapse-item__header) {
                font-size: 13px;
                color: #409EFF;
              }

              :deep(.el-table) {
                font-size: 12px;
              }
            }
          }
        }
      }
    }
  }

  .image-preview {
    position: relative;
    padding: 10px 20px;
    border-top: 1px solid #ebeef5;
    background-color: #fafafa;

    :deep(.el-image) {
      max-height: 100px;
      border-radius: 8px;
    }

    .remove-image {
      position: absolute;
      top: 5px;
      right: 25px;
      font-size: 18px;
      cursor: pointer;
      color: #909399;

      &:hover {
        color: #f56c6c;
      }
    }
  }

  .input-area {
    border-top: 1px solid #ebeef5;
    padding: 15px 20px;

    .input-wrapper {
      display: flex;
      gap: 10px;
      align-items: flex-start;

      .image-upload {
        flex-shrink: 0;
      }
    }

    .input-actions {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 10px;

      .tool-info {
        font-size: 12px;
        color: #909399;
      }
    }
  }
}

.tools-flow {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;

  .tool-checkbox {
    margin-right: 0;
    
    :deep(.el-checkbox__label) {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      
      .tool-desc {
        font-size: 12px;
        color: #909399;
        margin-top: 4px;
        font-weight: normal;
      }
    }
  }
}

:deep(.message-text) {
  p {
    margin: 0 0 8px 0;
    &:last-child {
      margin-bottom: 0;
    }
  }
  pre {
    background-color: #f5f7fa;
    padding: 8px;
    border-radius: 4px;
    overflow-x: auto;
    font-size: 13px;
  }
  code {
    background-color: #f5f7fa;
    padding: 2px 4px;
    border-radius: 3px;
    font-size: 13px;
  }
  ul, ol {
    padding-left: 20px;
    margin: 8px 0;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    margin: 8px 0;
    th, td {
      border: 1px solid #ebeef5;
      padding: 6px 10px;
      text-align: left;
    }
    th {
      background-color: #f5f7fa;
    }
  }
}
</style>
