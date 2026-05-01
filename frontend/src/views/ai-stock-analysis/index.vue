<template>
  <div class="ai-agent-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <div class="header-left">
            <span class="title">🤖 AI 股票分析师</span>
            <el-tag type="success" size="small" v-if="agentStatus.llm_configured">AI 已就绪</el-tag>
            <el-tag type="warning" size="small" v-else>未配置 AI</el-tag>
          </div>
          <el-link type="primary" href="/settings" target="_blank" style="font-size: 13px;">
            <el-icon><Setting /></el-icon>
            前往配置 AI
          </el-link>
        </div>
      </template>

      <!-- 输入表单 -->
      <el-form :model="form" :rules="rules" ref="analysisFormRef" class="analysis-form">
        <el-row :gutter="20" class="form-row">
          <el-col :xs="24" :sm="12" :md="8" :lg="6">
            <el-form-item label="股票代码" prop="symbol">
              <el-input 
                v-model="form.symbol" 
                placeholder="如：600519" 
                clearable
                @keyup.enter="handleAnalyze"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :xs="12" :sm="12" :md="8" :lg="5">
            <el-form-item label="分析类型">
              <el-select v-model="form.analysis_type" style="width: 100%">
                <el-option label="AI 智能分析" value="ai" />
                <el-option label="完整分析" value="full" />
                <el-option label="K 线分析" value="kline" />
                <el-option label="基础分析" value="basic" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="12" :sm="12" :md="8" :lg="5">
            <el-form-item label="K 线天数">
              <el-input-number 
                v-model="form.days" 
                :min="1" 
                :max="365" 
                :step="1" 
                style="width: 100%" 
                controls-position="right" 
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="24" :md="24" :lg="8">
            <el-form-item>
              <el-button 
                type="primary" 
                @click="handleAnalyze" 
                :loading="analyzing" 
                size="large" 
                style="width: 100%"
              >
                <el-icon><Document /></el-icon>
                {{ analyzing ? '分析中...' : '开始分析' }}
              </el-button>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <!-- 分析过程（左右分栏） -->
      <div v-if="streamEvents.length > 0 || analysisResult" class="analysis-container">
        <el-row :gutter="20">
          <!-- 左侧：AI 思考过程 -->
          <el-col :xs="24" :sm="24" :md="12" :lg="10" class="left-panel">
            <div class="thinking-process">
              <el-divider content-position="left">
                <el-icon><VideoCamera /></el-icon>
                AI 思考过程
              </el-divider>

              <div class="event-timeline">
                <el-timeline>
                  <el-timeline-item
                    v-for="(event, index) in streamEvents"
                    :key="index"
                    :timestamp="event.time"
                    placement="top"
                    :type="getEventType(event.type)"
                    :icon="getEventIcon(event.type)"
                  >
                    <el-card :class="['event-card', getEventCardClass(event.type)]">
                      <h4>{{ getEventTitle(event) }}</h4>
                      
                      <!-- 思考事件 -->
                      <div v-if="event.type === 'thinking'" class="event-content">
                        <p>{{ event.message }}</p>
                      </div>

                      <!-- 工具调用事件 -->
                      <div v-if="event.type === 'tool_call'" class="event-content">
                        <p><strong>工具：</strong>{{ event.tool }}</p>
                        <p><strong>参数：</strong></p>
                        <div class="preview-content">
                          <pre class="code-block-preview">{{ formatPreview(JSON.stringify(event.arguments, null, 2)) }}</pre>
                        </div>
                        <el-button 
                          v-if="JSON.stringify(event.arguments).length > 100"
                          type="primary" 
                          size="small"
                          @click="showDetail('tool-args', JSON.stringify(event.arguments, null, 2), '工具调用参数')"
                          class="view-detail-btn"
                        >
                          查看详情
                        </el-button>
                      </div>

                      <!-- 工具结果事件 -->
                      <div v-if="event.type === 'tool_result'" class="event-content">
                        <el-alert
                          :title="event.success ? '工具执行成功' : '工具执行失败'"
                          :type="event.success ? 'success' : 'error'"
                          :closable="false"
                          show-icon
                        >
                          <p v-if="event.success"><strong>结果：</strong></p>
                          <div v-if="event.success" class="preview-content">
                            <pre class="result-block-preview">{{ formatPreview(event.result) }}</pre>
                          </div>
                          <p v-else><strong>错误：</strong>{{ event.error }}</p>
                          <el-button 
                            v-if="event.success && event.result && event.result.length > 200"
                            type="primary" 
                            size="small"
                            @click="showDetail('tool-result', event.result, '工具执行结果')"
                            class="view-detail-btn"
                          >
                            查看详情
                          </el-button>
                        </el-alert>
                      </div>

                      <!-- 思考内容事件 -->
                      <div v-if="event.type === 'thought'" class="event-content thought-content">
                        <div class="preview-content">
                          <p class="thought-text-preview">{{ formatPreview(event.content) }}</p>
                        </div>
                        <el-button 
                          v-if="event.content && event.content.length > 300"
                          type="primary" 
                          size="small"
                          @click="showDetail('thought', event.content, 'AI 思考内容')"
                          class="view-detail-btn"
                        >
                          查看详情
                        </el-button>
                      </div>

                      <!-- 结束事件 -->
                      <div v-if="event.type === 'end'" class="event-content">
                        <el-alert
                          title="分析完成"
                          type="success"
                          :closable="false"
                          show-icon
                        >
                          <p><strong>总迭代次数：</strong>{{ event.metadata?.iterations || 0 }}</p>
                          <p><strong>使用工具数：</strong>{{ event.metadata?.tool_calls || 0 }}</p>
                        </el-alert>
                      </div>

                      <!-- 错误事件 -->
                      <div v-if="event.type === 'error'" class="event-content">
                        <el-alert
                          title="分析过程出错"
                          type="error"
                          :closable="false"
                          show-icon
                        >
                          <p>{{ event.message }}</p>
                        </el-alert>
                      </div>
                    </el-card>
                  </el-timeline-item>
                </el-timeline>
              </div>
            </div>
          </el-col>

          <!-- 右侧：AI 分析报告 -->
          <el-col :xs="24" :sm="24" :md="12" :lg="14" class="right-panel">
            <div class="analysis-report">
              <el-divider content-position="left">
                <el-icon><Document /></el-icon>
                AI 分析报告
              </el-divider>

              <div v-if="analysisResult?.data?.ai_generated" class="report-content">
                <el-alert
                  title="AI 生成内容，仅供参考，不构成投资建议"
                  type="info"
                  :closable="false"
                  show-icon
                  class="ai-disclaimer"
                />
                <div class="report-text" v-html="formatReport(analysisResult.data?.report || analysisResult.report)"></div>
              </div>

              <div v-else-if="analysisResult" class="report-content">
                <!-- 非 AI 分析报告 -->
                <div class="report-text" v-html="formatReport(analysisResult.report)"></div>
              </div>

              <el-empty v-else description="分析中，请稍候..." :image-size="150" />
            </div>
          </el-col>
        </el-row>
      </div>

      <!-- 详情 Dialog -->
      <el-dialog
        v-model="detailDialog.visible"
        :title="detailDialog.title"
        width="80%"
        top="5vh"
        destroy-on-close
      >
        <div class="detail-content">
          <pre v-if="detailDialog.type === 'code'" class="full-code-block">{{ detailDialog.content }}</pre>
          <div v-else class="full-text-content" v-html="formatReport(detailDialog.content)"></div>
        </div>
        <template #footer>
          <el-button @click="detailDialog.visible = false">关闭</el-button>
        </template>
      </el-dialog>

      <!-- 空状态 -->
      <el-empty v-if="!streamEvents.length && !analysisResult" description="请输入股票代码开始分析" :image-size="200" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElNotification } from 'element-plus'
import { Search, TrendCharts, Document, Setting, VideoCamera, Clock, Connection, Warning, Check, Failed } from '@element-plus/icons-vue'
import axios from 'axios'
import MarkdownIt from 'markdown-it'

// 初始化 Markdown 渲染器
const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
  breaks: true
})

// API 基础 URL
const API_BASE = '/api'

// 表单引用
const analysisFormRef = ref(null)

// 表单数据
const form = reactive({
  symbol: '',
  analysis_type: 'ai',
  days: 60
})

// 展开/收起状态
const expandedCards = ref({})

// 详情 Dialog 状态
const detailDialog = reactive({
  visible: false,
  type: 'code', // 'code' | 'text'
  content: '',
  title: ''
})

// 切换展开/收起
const toggleExpand = (cardId) => {
  expandedCards.value[cardId] = !expandedCards.value[cardId]
}

// 显示详情
const showDetail = (type, content, title) => {
  detailDialog.type = type === 'thought' ? 'text' : 'code'
  detailDialog.content = content
  detailDialog.title = title
  detailDialog.visible = true
}

// 格式化预览内容（截取前 N 个字符）
const formatPreview = (text, maxLength = 300) => {
  if (!text) return ''
  if (text.length <= maxLength) return text
  return text.substring(0, maxLength) + '...'
}

// 表单验证规则
const rules = {
  symbol: [
    { required: true, message: '请输入股票代码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '股票代码格式不正确（6 位数字）', trigger: 'blur' }
  ]
}

// 状态
const analyzing = ref(false)
const analysisResult = ref(null)
const streamEvents = ref([])
let eventSource = null

// Agent 状态
const agentStatus = reactive({
  llm_configured: false,
  llm_model: '',
  initialized: false
})

// 加载 Agent 状态
onMounted(async () => {
  await loadAgentStatus()
})

// 加载 Agent 状态
const loadAgentStatus = async () => {
  try {
    const res = await axios.get(`${API_BASE}/agent/status`)
    if (res.data.code === 200) {
      agentStatus.llm_configured = res.data.data.llm_configured
      agentStatus.llm_model = res.data.data.llm_model
      agentStatus.initialized = res.data.data.agent_initialized
    }
  } catch (error) {
    console.error('加载 Agent 状态失败:', error)
  }
}

// 分析股票
const handleAnalyze = async () => {
  console.log('开始分析按钮被点击')
  console.log('当前表单值:', JSON.parse(JSON.stringify(form)))
  
  if (!analysisFormRef.value) {
    console.error('表单引用为空')
    return
  }
  
  console.log('开始验证表单')
  
  await analysisFormRef.value.validate(async (valid) => {
    console.log('表单验证结果:', valid)
    
    if (!valid) {
      console.error('表单验证失败')
      ElMessage.error('请填写完整的表单信息')
      return
    }
    
    console.log('表单验证通过，开始分析')
    console.log('分析类型:', form.analysis_type, '股票代码:', form.symbol, '天数:', form.days)
    analyzing.value = true
    analysisResult.value = null
    streamEvents.value = []
    
    console.log('使用流式分析（所有类型）')
    // 所有分析类型都使用流式分析
    await startStreamAnalysis()
  })
}

// 开始流式分析
const startStreamAnalysis = async () => {
  try {
    console.log('开始流式分析，请求 URL:', `${API_BASE}/agent/analyze/stream`)
    console.log('请求参数:', {
      symbol: form.symbol,
      analysis_type: form.analysis_type,
      days: form.days,
      use_ai: true
    })
    
    // 使用 EventSource 接收 SSE 流
    const response = await fetch(`${API_BASE}/agent/analyze/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        symbol: form.symbol,
        analysis_type: form.analysis_type,
        days: form.days,
        use_ai: true
      })
    })

    console.log('响应状态:', response.status, response.ok)
    
    if (!response.ok) {
      throw new Error('流式分析请求失败')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let eventCount = 0

    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        console.log('流式读取完成，总事件数:', eventCount)
        break
      }

      const text = decoder.decode(value, { stream: true })
      console.log('收到原始数据:', text)
      
      buffer += text
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        console.log('处理行:', line)
        if (line.startsWith('data: ')) {
          const data = JSON.parse(line.slice(6))
          console.log('解析数据:', data)
          eventCount++
          processStreamEvent(data)
        }
      }
    }

    ElMessage.success('分析完成')
  } catch (error) {
    console.error('流式分析失败:', error)
    ElMessage.error('流式分析失败：' + error.message)
  } finally {
    analyzing.value = false
  }
}

// 处理流式事件
const processStreamEvent = (event) => {
  const now = new Date()
  const timeStr = now.toLocaleTimeString()

  console.log('收到流式事件:', event)

  streamEvents.value.push({
    ...event,
    time: timeStr
  })

  console.log('当前事件列表:', streamEvents.value.length)

  // 如果是结束事件，显示最终报告
  if (event.type === 'end') {
    analysisResult.value = {
      success: event.success,
      symbol: form.symbol,
      data: {
        ai_generated: true,
        report: event.content
      },
      errors: event.errors,
      analysis_type: form.analysis_type
    }
    console.log('分析完成，显示报告:', analysisResult.value)
  }

  // 滚动到底部
  setTimeout(() => {
    const timeline = document.querySelector('.event-timeline')
    if (timeline) {
      timeline.scrollTop = timeline.scrollHeight
    }
  }, 100)
}

// 开始普通分析
const startNormalAnalysis = async () => {
  try {
    const res = await axios.post(`${API_BASE}/agent/analyze`, {
      symbol: form.symbol,
      analysis_type: form.analysis_type,
      days: form.days,
      use_ai: form.analysis_type === 'ai'
    })
    
    if (res.data.code === 200) {
      analysisResult.value = res.data.data
      
      if (analysisResult.value.success) {
        ElMessage.success('分析完成')
      } else {
        ElMessage.warning('分析完成，但出现一些错误')
      }
    } else {
      ElMessage.error('分析失败')
    }
  } catch (error) {
    console.error('分析失败:', error)
    ElMessage.error('分析失败：' + (error.response?.data?.detail || error.message))
  } finally {
    analyzing.value = false
  }
}

// 格式化报告（Markdown 渲染）
const formatReport = (report) => {
  if (!report) return ''
  
  // 使用 markdown-it 渲染 Markdown 格式
  return md.render(report)
}

// 获取价格样式类
const getPriceClass = (changePercent) => {
  if (changePercent === undefined || changePercent === null) return ''
  if (changePercent > 0) return 'price-up'
  if (changePercent < 0) return 'price-down'
  return ''
}

// 获取分析类型标签
const getAnalysisTypeTag = (type) => {
  const map = {
    'ai': 'success',
    'full': 'primary',
    'kline': 'warning',
    'basic': 'info'
  }
  return map[type] || 'info'
}

// 获取事件类型
const getEventType = (type) => {
  const map = {
    'start': 'primary',
    'thinking': 'primary',
    'tool_call': 'warning',
    'tool_result': 'success',
    'thought': 'primary',
    'end': 'success',
    'error': 'danger'
  }
  return map[type] || 'info'
}

// 获取事件图标
const getEventIcon = (type) => {
  const map = {
    'start': Connection,
    'thinking': Clock,
    'tool_call': TrendCharts,
    'tool_result': Check,
    'thought': Document,
    'end': Check,
    'error': Failed
  }
  return map[type] || Clock
}

// 获取事件标题
const getEventTitle = (event) => {
  const map = {
    'start': '开始分析',
    'thinking': 'AI 思考中',
    'tool_call': '调用工具',
    'tool_result': event.success ? '工具执行成功' : '工具执行失败',
    'thought': 'AI 分析',
    'end': '分析完成',
    'error': '出现错误'
  }
  return map[event.type] || '事件'
}

// 获取事件卡片样式类
const getEventCardClass = (type) => {
  const map = {
    'thinking': 'card-thinking',
    'tool_call': 'card-tool-call',
    'tool_result': 'card-tool-result',
    'thought': 'card-thought',
    'end': 'card-end',
    'error': 'card-error'
  }
  return map[type] || 'card-default'
}

// 获取分析类型标签文本
const getAnalysisTypeLabel = (type) => {
  const map = {
    'ai': 'AI 智能',
    'full': '完整分析',
    'kline': 'K 线分析',
    'basic': '基础分析'
  }
  return map[type] || '基础分析'
}

// 获取趋势标签
const getTrendTag = (trend) => {
  const map = {
    '强势上涨': 'success',
    '上涨': 'success',
    '下跌': 'danger',
    '强势下跌': 'danger',
    '不明': 'info'
  }
  return map[trend] || 'info'
}
</script>

<style scoped lang="scss">
.ai-agent-container {
  padding: 20px;
}

.box-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  
  .header-left {
    display: flex;
    align-items: center;
    gap: 10px;
    
    .title {
      font-size: 18px;
      font-weight: bold;
    }
  }
}

.analysis-form {
  margin-bottom: 20px;
}

.form-row {
  margin-bottom: 10px;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
}

// 分析容器（左右分栏）
.analysis-container {
  margin-top: 20px;
  
  .left-panel,
  .right-panel {
    margin-bottom: 20px;
  }
}

// 思考过程面板
.thinking-process {
  .event-timeline {
    max-height: 700px;
    overflow-y: auto;
    padding: 15px;
    background: #f5f7fa;
    border-radius: 4px;
    
    .el-timeline-item {
      margin-bottom: 15px;
    }
    
    .event-card {
      transition: all 0.3s;
      
      &:hover {
        box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
      }
      
      h4 {
        margin: 0 0 10px 0;
        font-size: 14px;
        color: #303133;
      }
      
      .event-content {
        p {
          margin: 5px 0;
          font-size: 13px;
          color: #606266;
        }
        
        &.thought-content {
          .thought-text {
            white-space: pre-wrap;
            line-height: 1.8;
          }
        }
      }
    }
  }
}

// 可展开/收起的内容（已移除，改用 Dialog）
.preview-content {
  margin: 8px 0;
  
  .code-block-preview,
  .result-block-preview,
  .thought-text-preview {
    background: #f4f4f5;
    padding: 10px;
    border-radius: 4px;
    border: 1px solid #e9e9eb;
    font-size: 12px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-all;
    max-height: 200px;
    overflow-y: auto;
    margin: 0;
  }
  
  .thought-text-preview {
    background: transparent;
    border: none;
    padding: 5px 0;
  }
}

.view-detail-btn {
  margin-top: 8px;
}

// 详情 Dialog 样式
.detail-content {
  max-height: 70vh;
  overflow-y: auto;
  
  .full-code-block {
    background: #f4f4f5;
    padding: 15px;
    border-radius: 4px;
    border: 1px solid #e9e9eb;
    font-size: 13px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-all;
    margin: 0;
  }
  
  .full-text-content {
    line-height: 1.8;
    font-size: 14px;
    
    // Markdown 渲染样式
    ::v-deep(h1),
    ::v-deep(h2),
    ::v-deep(h3),
    ::v-deep(h4),
    ::v-deep(h5),
    ::v-deep(h6) {
      margin-top: 20px;
      margin-bottom: 10px;
      font-weight: bold;
      color: #303133;
    }
    
    ::v-deep(h1) {
      font-size: 24px;
      border-bottom: 2px solid #409eff;
      padding-bottom: 8px;
    }
    
    ::v-deep(h2) {
      font-size: 20px;
      border-bottom: 1px solid #e9e9eb;
      padding-bottom: 6px;
    }
    
    ::v-deep(h3) {
      font-size: 18px;
    }
    
    ::v-deep(p) {
      margin: 10px 0;
      line-height: 1.8;
    }
    
    ::v-deep(ul),
    ::v-deep(ol) {
      margin: 10px 0;
      padding-left: 20px;
      
      li {
        margin: 5px 0;
        line-height: 1.6;
      }
    }
    
    ::v-deep(table) {
      width: 100%;
      border-collapse: collapse;
      margin: 15px 0;
      background: #fff;
      
      th,
      td {
        border: 1px solid #e9e9eb;
        padding: 10px;
        text-align: left;
      }
      
      th {
        background: #f5f7fa;
        font-weight: bold;
        color: #303133;
      }
      
      tr:nth-child(even) {
        background: #fafafa;
      }
      
      tr:hover {
        background: #f0f9ff;
      }
    }
    
    ::v-deep(code) {
      background: #f4f4f5;
      padding: 2px 6px;
      border-radius: 3px;
      font-size: 13px;
      color: #e6a23c;
    }
    
    ::v-deep(pre) {
      background: #282c34;
      color: #abb2bf;
      padding: 15px;
      border-radius: 4px;
      overflow-x: auto;
      margin: 15px 0;
      
      code {
        background: transparent;
        padding: 0;
        color: inherit;
      }
    }
    
    ::v-deep(blockquote) {
      border-left: 4px solid #409eff;
      padding: 10px 15px;
      margin: 15px 0;
      background: #ecf5ff;
      color: #606266;
    }
    
    ::v-deep(hr) {
      border: none;
      border-top: 1px solid #e9e9eb;
      margin: 20px 0;
    }
    
    ::v-deep(a) {
      color: #409eff;
      text-decoration: none;
      
      &:hover {
        text-decoration: underline;
      }
    }
    
    ::v-deep(strong) {
      font-weight: bold;
      color: #303133;
    }
    
    ::v-deep(em) {
      font-style: italic;
    }
  }
}

// 卡片样式
.event-card {
  &.card-thinking {
    border-left: 3px solid #409eff;
  }
  
  &.card-tool-call {
    border-left: 3px solid #e6a23c;
  }
  
  &.card-tool-result {
    border-left: 3px solid #67c23a;
  }
  
  &.card-thought {
    border-left: 3px solid #909399;
  }
  
  &.card-end {
    border-left: 3px solid #67c23a;
  }
  
  &.card-error {
    border-left: 3px solid #f56c6c;
  }
  
  &.card-default {
    border-left: 3px solid #dcdfe6;
  }
}

// 分析报告面板
.analysis-report {
  .report-content {
    .ai-disclaimer {
      margin-bottom: 15px;
    }
    
    .report-text {
      background: #f5f7fa;
      padding: 20px;
      border-radius: 4px;
      border: 1px solid #e9e9eb;
      line-height: 1.8;
      font-size: 14px;
      max-height: 800px;
      overflow-y: auto;
      
      // Markdown 渲染样式
      ::v-deep(h1),
      ::v-deep(h2),
      ::v-deep(h3),
      ::v-deep(h4),
      ::v-deep(h5),
      ::v-deep(h6) {
        margin-top: 20px;
        margin-bottom: 10px;
        font-weight: bold;
        color: #303133;
      }
      
      ::v-deep(h1) {
        font-size: 24px;
        border-bottom: 2px solid #409eff;
        padding-bottom: 8px;
      }
      
      ::v-deep(h2) {
        font-size: 20px;
        border-bottom: 1px solid #e9e9eb;
        padding-bottom: 6px;
      }
      
      ::v-deep(h3) {
        font-size: 18px;
      }
      
      ::v-deep(h4) {
        font-size: 16px;
      }
      
      ::v-deep(p) {
        margin: 10px 0;
        line-height: 1.8;
      }
      
      ::v-deep(ul),
      ::v-deep(ol) {
        margin: 10px 0;
        padding-left: 20px;
        
        li {
          margin: 5px 0;
          line-height: 1.6;
        }
      }
      
      ::v-deep(table) {
        width: 100%;
        border-collapse: collapse;
        margin: 15px 0;
        background: #fff;
        
        th,
        td {
          border: 1px solid #e9e9eb;
          padding: 10px;
          text-align: left;
        }
        
        th {
          background: #f5f7fa;
          font-weight: bold;
          color: #303133;
        }
        
        tr:nth-child(even) {
          background: #fafafa;
        }
        
        tr:hover {
          background: #f0f9ff;
        }
      }
      
      ::v-deep(code) {
        background: #f4f4f5;
        padding: 2px 6px;
        border-radius: 3px;
        font-size: 13px;
        color: #e6a23c;
      }
      
      ::v-deep(pre) {
        background: #282c34;
        color: #abb2bf;
        padding: 15px;
        border-radius: 4px;
        overflow-x: auto;
        margin: 15px 0;
        
        code {
          background: transparent;
          padding: 0;
          color: inherit;
        }
      }
      
      ::v-deep(blockquote) {
        border-left: 4px solid #409eff;
        padding: 10px 15px;
        margin: 15px 0;
        background: #ecf5ff;
        color: #606266;
      }
      
      ::v-deep(hr) {
        border: none;
        border-top: 1px solid #e9e9eb;
        margin: 20px 0;
      }
      
      ::v-deep(a) {
        color: #409eff;
        text-decoration: none;
        
        &:hover {
          text-decoration: underline;
        }
      }
      
      ::v-deep(strong) {
        font-weight: bold;
        color: #303133;
      }
      
      ::v-deep(em) {
        font-style: italic;
      }
    }
  }
}

// 响应式布局
@media (max-width: 768px) {
  .analysis-container {
    .left-panel,
    .right-panel {
      margin-bottom: 15px;
    }
  }
  
  .thinking-process {
    .event-timeline {
      max-height: 500px;
    }
  }
  
  .analysis-report {
    .report-text {
      max-height: 600px;
    }
  }
}

// 价格样式
.price-up {
  color: #f56c6c;
  font-weight: bold;
}

.price-down {
  color: #67c23a;
  font-weight: bold;
}
</style>
