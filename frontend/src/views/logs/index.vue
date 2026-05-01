<template>
  <div class="logs-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">日志查看</span>
          <div class="header-actions">
            <el-button @click="refreshLogs" :loading="loading" circle size="small">
              <el-icon><Refresh /></el-icon>
            </el-button>
          </div>
        </div>
      </template>

      <!-- Tab 切换 -->
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="系统日志" name="system" />
        <el-tab-pane label="Agent 日志" name="agent" />
      </el-tabs>

      <!-- Agent 日志统计 -->
      <div v-if="activeTab === 'agent'" class="agent-stats">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-statistic title="总会话数" :value="agentStats.total_sessions" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="总工具调用" :value="agentStats.total_tools_used" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="平均迭代" :value="agentStats.avg_iterations_per_session" :precision="2" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="成功率" :value="agentStats.success_rate" :precision="2" suffix="%" />
          </el-col>
        </el-row>
      </div>

      <!-- Agent 日志会话列表 -->
      <div v-if="activeTab === 'agent'">
        <!-- 日期选择 -->
        <div class="filter-bar">
          <el-date-picker
            v-model="selectedDate"
            type="date"
            placeholder="选择日期"
            value-format="YYYY-MM-DD"
            @change="loadAgentSessions"
            style="width: 200px"
          />
        </div>

        <!-- 会话列表 -->
        <el-table :data="agentSessions" style="width: 100%" v-loading="loading">
          <el-table-column prop="session_id" label="会话 ID" width="180" />
          <el-table-column prop="start_time" label="开始时间" width="180" />
          <el-table-column prop="input" label="用户输入" show-overflow-tooltip />
          <el-table-column prop="iterations" label="迭代次数" width="100" align="center" />
          <el-table-column prop="tools_used" label="工具调用" width="100" align="center" />
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="row.has_error ? 'danger' : 'success'">
                {{ row.has_error ? '有错误' : '成功' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" align="center">
            <template #default="{ row }">
              <el-button type="primary" size="small" @click="viewAgentDetail(row)">
                查看详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 系统日志内容 -->
      <div v-if="activeTab === 'system'">
        <!-- 筛选条件 -->
        <el-form :inline="true" class="filter-form">
          <el-form-item label="模块">
            <el-select v-model="selectedModule" placeholder="选择模块" @change="onModuleChange" style="width: 160px">
              <el-option
                v-for="mod in modules"
                :key="mod"
                :label="getModuleLabel(mod)"
                :value="mod"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="日期">
            <el-select v-model="selectedDate" placeholder="选择日期" @change="loadLogs" style="width: 160px">
              <el-option
                v-for="date in logDates"
                :key="date"
                :label="date"
                :value="date"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="级别">
            <el-select v-model="selectedLevel" placeholder="全部级别" clearable @change="loadLogs" style="width: 120px">
              <el-option label="DEBUG" value="DEBUG" />
              <el-option label="INFO" value="INFO" />
              <el-option label="WARNING" value="WARNING" />
              <el-option label="ERROR" value="ERROR" />
              <el-option label="CRITICAL" value="CRITICAL" />
            </el-select>
          </el-form-item>
          <el-form-item label="关键词">
            <el-input
              v-model="keyword"
              placeholder="搜索关键词"
              clearable
              @keyup.enter="loadLogs"
              style="width: 200px"
            >
              <template #append>
                <el-button @click="loadLogs">
                  <el-icon><Search /></el-icon>
                </el-button>
              </template>
            </el-input>
          </el-form-item>
        </el-form>

        <!-- 日志统计 -->
        <div class="log-stats" v-if="logContent.total_lines > 0">
          <el-tag type="info" size="small">总行数：{{ logContent.total_lines }}</el-tag>
          <el-tag type="success" size="small" v-if="logContent.level_counts.INFO">INFO：{{ logContent.level_counts.INFO }}</el-tag>
          <el-tag type="warning" size="small" v-if="logContent.level_counts.WARNING">WARNING：{{ logContent.level_counts.WARNING }}</el-tag>
          <el-tag type="danger" size="small" v-if="logContent.level_counts.ERROR">ERROR：{{ logContent.level_counts.ERROR }}</el-tag>
          <el-tag type="danger" size="small" v-if="logContent.level_counts.CRITICAL">CRITICAL：{{ logContent.level_counts.CRITICAL }}</el-tag>
        </div>

        <!-- 日志内容 -->
        <div class="log-content-wrapper">
          <div class="log-content" ref="logContentRef">
            <div v-if="logLines.length === 0" class="empty-log">
              <el-empty description="暂无日志数据" />
            </div>
            <div v-else class="log-lines">
              <div
                v-for="(line, index) in logLines"
                :key="index"
                class="log-line"
                :class="getLineClass(line)"
              >
                <span class="line-number">{{ offset + index + 1 }}</span>
                <span class="line-text">{{ line }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 分页 -->
        <div class="pagination-wrapper" v-if="logContent.has_more || offset > 0">
          <el-pagination
            v-model:current-page="currentPage"
            :page-size="pageSize"
            :total="logContent.total_lines"
            layout="prev, pager, next, jumper"
            @current-change="onPageChange"
          />
        </div>

        <!-- 操作按钮 -->
        <div class="action-bar">
          <el-button type="danger" @click="showClearDialog = true" :disabled="!selectedModule">
            <el-icon><Delete /></el-icon>
            清理日志
          </el-button>
          <el-button @click="exportLogs" :disabled="logLines.length === 0">
            <el-icon><Download /></el-icon>
            导出日志
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- Agent 会话详情对话框 -->
    <el-dialog
      v-model="agentDetailVisible"
      title="Agent 会话详情"
      width="80%"
      top="5vh"
    >
      <div v-if="currentAgentDetail" class="session-detail">
        <!-- 基本信息 -->
        <el-descriptions title="基本信息" :column="3" border>
          <el-descriptions-item label="会话 ID">{{ currentAgentDetail.session_id }}</el-descriptions-item>
          <el-descriptions-item label="迭代次数">{{ currentAgentDetail.iterations }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="currentAgentDetail.has_error ? 'danger' : 'success'">
              {{ currentAgentDetail.has_error ? '有错误' : '成功' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="用户输入" :span="3">{{ currentAgentDetail.user_input }}</el-descriptions-item>
          <el-descriptions-item label="AI 响应" :span="3">
            <div class="ai-response">{{ currentAgentDetail.ai_response || '无' }}</div>
          </el-descriptions-item>
        </el-descriptions>

        <!-- 工具调用记录 -->
        <div class="tool-calls" v-if="currentAgentDetail.tool_calls && currentAgentDetail.tool_calls.length > 0">
          <h3>工具调用记录</h3>
          <el-timeline>
            <el-timeline-item
              v-for="(call, index) in currentAgentDetail.tool_calls"
              :key="index"
              :timestamp="call.timestamp"
              placement="top"
            >
              <el-card>
                <h4>调用工具：{{ call.tool }}</h4>
                <p><strong>参数：</strong><code>{{ call.arguments }}</code></p>
                <p v-if="call.result"><strong>结果：</strong>{{ call.result }}</p>
              </el-card>
            </el-timeline-item>
          </el-timeline>
        </div>

        <!-- 完整日志 -->
        <div class="full-logs">
          <h3>完整日志</h3>
          <div class="log-container">
            <div
              v-for="(log, index) in currentAgentDetail.logs"
              :key="index"
              class="log-line"
              :class="log.level.toLowerCase()"
            >
              <span class="log-time">{{ log.timestamp }}</span>
              <span class="log-level">{{ log.level }}</span>
              <span class="log-message">{{ log.message }}</span>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 清理确认对话框 -->
    <el-dialog
      v-model="showClearDialog"
      title="清理日志"
      width="400px"
    >
      <el-form>
        <el-form-item label="清理范围">
          <el-radio-group v-model="clearScope">
            <el-radio label="date">仅清理选中日期</el-radio>
            <el-radio label="module">清理该模块所有日志</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showClearDialog = false">取消</el-button>
        <el-button type="danger" @click="clearLogs" :loading="clearing">确认清理</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh,
  Search,
  Delete,
  Download
} from '@element-plus/icons-vue'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

const activeTab = ref('system')
const loading = ref(false)
const clearing = ref(false)
const showClearDialog = ref(false)
const clearScope = ref('date')

// Agent 日志相关
const agentSessions = ref([])
const agentStats = ref({
  total_sessions: 0,
  total_tools_used: 0,
  avg_iterations_per_session: 0,
  success_rate: 0
})
const agentDetailVisible = ref(false)
const currentAgentDetail = ref(null)

// 系统日志相关
const modules = ref([])
const selectedModule = ref('')
const logDates = ref([])
const selectedDate = ref('')
const selectedLevel = ref('')
const keyword = ref('')

const logContent = ref({
  total_lines: 0,
  level_counts: {},
  lines: [],
  has_more: false
})
const offset = ref(0)
const pageSize = 500
const currentPage = ref(1)
const logContentRef = ref(null)

const logLines = computed(() => logContent.value.lines || [])

const moduleLabels = {
  'collector': '新闻采集',
  'sentiment': '情绪分析',
  'market_data': '行情数据',
  'storage': '数据存储',
  'mobile_control': '移动端控制',
  'system': '系统',
  'predictor': '预测模块',
  'services': '服务层',
  'daily_report': '日报生成',
  'daily_report_task': '日报任务'
}

function getModuleLabel(mod) {
  return moduleLabels[mod] || mod
}

// ===== Agent 日志相关函数 =====

async function loadAgentSessions() {
  loading.value = true
  try {
    const params = {}
    if (selectedDate.value) {
      params.date = selectedDate.value
    }

    const res = await axios.get(`${API_BASE}/api/agent-logs/sessions`, { params })
    agentSessions.value = res.data
  } catch (error) {
    console.error('加载 Agent 会话列表失败:', error)
    ElMessage.error('加载 Agent 会话列表失败')
  } finally {
    loading.value = false
  }
}

async function loadAgentStats() {
  try {
    const res = await axios.get(`${API_BASE}/api/agent-logs/stats`)
    agentStats.value = res.data
  } catch (error) {
    console.error('加载 Agent 统计信息失败:', error)
  }
}

async function viewAgentDetail(row) {
  try {
    const res = await axios.get(`${API_BASE}/api/agent-logs/sessions/${row.session_id}`)
    currentAgentDetail.value = res.data
    agentDetailVisible.value = true
  } catch (error) {
    console.error('加载 Agent 会话详情失败:', error)
    ElMessage.error('加载 Agent 会话详情失败')
  }
}

async function onTabChange(tab) {
  if (tab === 'agent') {
    await loadAgentSessions()
    await loadAgentStats()
  } else if (tab === 'system') {
    await loadModules()
  }
}

function getLineClass(line) {
  if (line.includes('[ERROR]') || line.includes('[CRITICAL]')) {
    return 'log-error'
  }
  if (line.includes('[WARNING]')) {
    return 'log-warning'
  }
  return ''
}

async function loadModules() {
  try {
    const res = await axios.get(`${API_BASE}/api/logs/modules`)
    modules.value = res.data || []
    if (modules.value.length > 0 && !selectedModule.value) {
      selectedModule.value = modules.value[0]
      await loadLogDates()
    }
  } catch (e) {
    ElMessage.error('加载模块列表失败')
  }
}

async function loadLogDates() {
  if (!selectedModule.value) return
  try {
    const res = await axios.get(`${API_BASE}/api/logs/modules/${selectedModule.value}/dates`)
    logDates.value = res.data || []
    if (logDates.value.length > 0 && !selectedDate.value) {
      selectedDate.value = logDates.value[0]
      await loadLogs()
    }
  } catch (e) {
    ElMessage.error('加载日期列表失败')
  }
}

async function loadLogs() {
  if (!selectedModule.value) return
  
  loading.value = true
  offset.value = (currentPage.value - 1) * pageSize
  
  try {
    const params = {
      module: selectedModule.value,
      lines: pageSize,
      offset: offset.value
    }
    if (selectedDate.value) params.date = selectedDate.value
    if (selectedLevel.value) params.level = selectedLevel.value
    if (keyword.value) params.keyword = keyword.value
    
    const res = await axios.get(`${API_BASE}/api/logs/content`, { params })
    logContent.value = res.data
  } catch (e) {
    const detail = e.response?.data?.detail || ''
    if (!detail.includes('日志文件不存在') && !detail.includes('模块日志目录不存在')) {
      ElMessage.error(detail || '加载日志失败')
    }
    logContent.value = { total_lines: 0, level_counts: {}, lines: [], has_more: false }
  } finally {
    loading.value = false
  }
}

function onModuleChange() {
  selectedDate.value = ''
  selectedLevel.value = ''
  keyword.value = ''
  currentPage.value = 1
  loadLogDates()
}

function onPageChange(page) {
  currentPage.value = page
  loadLogs()
}

function refreshLogs() {
  currentPage.value = 1
  loadLogs()
}

async function clearLogs() {
  clearing.value = true
  try {
    const params = { module: selectedModule.value }
    if (clearScope.value === 'date' && selectedDate.value) {
      params.date = selectedDate.value
    }
    
    await axios.post(`${API_BASE}/api/logs/clear`, null, { params })
    ElMessage.success('日志清理成功')
    showClearDialog.value = false
    
    await loadLogDates()
    if (logDates.value.length > 0) {
      selectedDate.value = logDates.value[0]
    } else {
      selectedDate.value = ''
    }
    await loadLogs()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '清理日志失败')
  } finally {
    clearing.value = false
  }
}

function exportLogs() {
  if (logLines.value.length === 0) return
  
  const content = logLines.value.join('\n')
  const blob = new Blob([content], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${selectedModule.value}_${selectedDate.value || 'latest'}.log`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('日志导出成功')
}

onMounted(() => {
  if (activeTab.value === 'agent') {
    loadAgentSessions()
    loadAgentStats()
  } else {
    loadModules()
  }
})
</script>

<style scoped>
.logs-container {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.title {
  font-size: 16px;
  font-weight: 600;
}

.filter-form {
  margin-bottom: 16px;
}

.log-stats {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.log-content-wrapper {
  border: 1px solid #ebeef5;
  border-radius: 4px;
  background: #1e1e1e;
  max-height: 600px;
  overflow: hidden;
}

.log-content {
  height: 600px;
  overflow-y: auto;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  padding: 12px;
}

.log-content::-webkit-scrollbar {
  width: 8px;
}

.log-content::-webkit-scrollbar-track {
  background: #2d2d2d;
}

.log-content::-webkit-scrollbar-thumb {
  background: #555;
  border-radius: 4px;
}

.log-content::-webkit-scrollbar-thumb:hover {
  background: #777;
}

.empty-log {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}

.log-lines {
  white-space: pre-wrap;
  word-break: break-all;
}

.log-line {
  display: flex;
  padding: 2px 0;
  border-bottom: 1px solid #2d2d2d;
}

.log-line:last-child {
  border-bottom: none;
}

.line-number {
  color: #858585;
  min-width: 50px;
  text-align: right;
  padding-right: 16px;
  user-select: none;
  flex-shrink: 0;
}

.line-text {
  color: #d4d4d4;
  flex: 1;
}

.log-line.log-error .line-text {
  color: #f48771;
}

.log-line.log-warning .line-text {
  color: #dcdcaa;
}

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

.action-bar {
  margin-top: 16px;
  display: flex;
  gap: 12px;
  justify-content: flex-end;
}

.agent-stats {
  margin: 20px 0;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 4px;
}

.filter-bar {
  margin-bottom: 16px;
}

.session-detail {
  max-height: 70vh;
  overflow-y: auto;
}

.ai-response {
  white-space: pre-wrap;
  background: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
}

.tool-calls {
  margin-top: 20px;
}

.tool-calls h3 {
  margin-bottom: 15px;
}

.full-logs {
  margin-top: 20px;
}

.full-logs h3 {
  margin-bottom: 15px;
}

.log-container {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 15px;
  border-radius: 4px;
  font-family: 'Courier New', monospace;
  font-size: 12px;
  max-height: 400px;
  overflow-y: auto;
}

.log-line {
  display: flex;
  margin-bottom: 5px;
}

.log-time {
  color: #569cd6;
  margin-right: 10px;
  white-space: nowrap;
}

.log-level {
  width: 80px;
  font-weight: bold;
  text-align: center;
}

.log-level.info {
  color: #4ec9b0;
}

.log-level.error {
  color: #f44747;
}

.log-level.warning {
  color: #dcdcaa;
}

.log-level.debug {
  color: #9cdcfe;
}

.log-message {
  flex: 1;
  word-break: break-all;
}
</style>
