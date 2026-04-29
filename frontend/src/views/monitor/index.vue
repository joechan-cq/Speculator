<template>
  <div class="monitor-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">系统状态监控</span>
          <el-button @click="refreshAll" :loading="loading" circle>
            <el-icon><Refresh /></el-icon>
          </el-button>
        </div>
      </template>

      <!-- 系统概览 -->
      <div class="system-overview">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-card shadow="hover" class="status-card">
              <div class="status-content">
                <el-icon :size="40" :color="systemStatusColor"><component :is="systemStatusIcon" /></el-icon>
                <div class="status-text">
                  <div class="status-label">系统状态</div>
                  <div class="status-value" :style="{ color: systemStatusColor }">{{ systemStatusText }}</div>
                </div>
              </div>
            </el-card>
          </el-col>
          <el-col :span="6">
            <el-card shadow="hover" class="status-card">
              <div class="status-content">
                <el-icon :size="40" :color="getRedisColor()"><Connection /></el-icon>
                <div class="status-text">
                  <div class="status-label">Redis</div>
                  <div class="status-text-group">
                    <div class="status-value" :style="{ color: getRedisColor() }">
                      {{ redisStatus.status === 'running' ? '运行中' : redisStatus.status }}
                    </div>
                    <div class="status-sub" v-if="redisStatus.status === 'running'">
                      端口：{{ redisStatus.port }}
                    </div>
                  </div>
                </div>
              </div>
            </el-card>
          </el-col>
          <el-col :span="6">
            <el-card shadow="hover" class="status-card">
              <div class="status-content">
                <el-icon :size="40" :color="getApiColor()"><Monitor /></el-icon>
                <div class="status-text">
                  <div class="status-label">API 服务</div>
                  <div class="status-text-group">
                    <div class="status-value" :style="{ color: getApiColor() }">
                      {{ apiStatus.status === 'running' ? '运行中' : apiStatus.status }}
                    </div>
                    <div class="status-sub" v-if="apiStatus.status === 'running'">
                      端口：{{ apiStatus.port }} | PID: {{ apiStatus.pid }} | {{ apiStatus.uptime }}
                    </div>
                  </div>
                </div>
              </div>
              <div class="service-controls" v-if="apiStatus.status !== 'stopped'">
                <el-button size="small" @click="controlService('api', 'stop')">停止</el-button>
                <el-button size="small" @click="controlService('api', 'restart')">重启</el-button>
              </div>
            </el-card>
          </el-col>
          <el-col :span="6">
            <el-card shadow="hover" class="status-card">
              <div class="status-content">
                <el-icon :size="40" :color="getCeleryColor()"><DataBoard /></el-icon>
                <div class="status-text">
                  <div class="status-label">Celery Worker</div>
                  <div class="status-text-group">
                    <div class="status-value" :style="{ color: getCeleryColor() }">
                      {{ celeryStatus.status === 'running' ? '工作中' : celeryStatus.status }}
                    </div>
                    <div class="status-sub" v-if="celeryStatus.status === 'running'">
                      Redis 端口：{{ redisStatus.port }} | PID: {{ celeryStatus.pid }} | {{ celeryStatus.uptime }}
                    </div>
                  </div>
                </div>
              </div>
              <div class="service-controls" v-if="celeryStatus.status !== 'stopped'">
                <el-button size="small" @click="controlService('celery', 'stop')">停止</el-button>
                <el-button size="small" @click="controlService('celery', 'restart')">重启</el-button>
              </div>
            </el-card>
          </el-col>
          <el-col :span="6">
            <el-card shadow="hover" class="status-card">
              <div class="status-content">
                <el-icon :size="40" :color="getMcpColor()"><Monitor /></el-icon>
                <div class="status-text">
                  <div class="status-label">MCP Server</div>
                  <div class="status-text-group">
                    <div class="status-value" :style="{ color: getMcpColor() }">
                      {{ mcpStatus.running }}/{{ mcpStatus.total }}
                    </div>
                    <div class="status-sub">
                      {{ mcpStatus.running }} 个运行中 | 共 {{ mcpStatus.total }} 个
                    </div>
                  </div>
                </div>
              </div>
              <div class="service-controls">
                <el-button size="small" @click="showMcpDetail">详情</el-button>
                <el-button size="small" @click="refreshMcp" :loading="mcpRefreshing" circle>
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>
        
        <!-- 启动按钮（如果服务已停止） -->
        <div class="start-buttons" style="margin-top: 20px;">
          <el-button 
            v-if="apiStatus.status === 'stopped'" 
            type="primary" 
            @click="controlService('api', 'start')"
            :loading="controlling"
          >
            <el-icon><VideoPlay /></el-icon>
            启动 API 服务
          </el-button>
          <el-button 
            v-if="celeryStatus.status === 'stopped'" 
            type="warning" 
            @click="controlService('celery', 'start')"
            :loading="controlling"
          >
            <el-icon><VideoPlay /></el-icon>
            启动 Celery Worker
          </el-button>
        </div>
      </div>

      <!-- 系统资源和任务队列 -->
      <div class="service-details">
        <!-- 系统资源 -->
        <el-card class="box-card" style="margin-bottom: 20px;">
          <template #header>
            <div class="card-header">
              <span class="title">系统资源</span>
            </div>
          </template>
          <div class="resource-panel">
            <el-row :gutter="20">
              <el-col :span="12">
                <el-card>
                  <template #header>
                    <div class="card-header">
                      <span>CPU 使用率</span>
                      <el-tag type="success">{{ cpuUsage }}%</el-tag>
                    </div>
                  </template>
                  <el-progress :percentage="cpuUsage" :color="cpuColor" />
                </el-card>
              </el-col>
              <el-col :span="12">
                <el-card>
                  <template #header>
                    <div class="card-header">
                      <span>内存使用</span>
                      <el-tag type="warning">{{ memoryUsage }} MB</el-tag>
                    </div>
                  </template>
                  <el-progress :percentage="memoryPercentage" :color="memoryColor" :format="memoryFormat" />
                </el-card>
              </el-col>
            </el-row>

            <el-card class="mt-4">
              <template #header>
                <span>磁盘使用</span>
              </template>
              <el-progress :percentage="diskUsage" :color="diskColor" :format="diskFormat" />
            </el-card>
          </div>
        </el-card>

        <!-- 任务队列 -->
        <el-card class="box-card">
          <template #header>
            <div class="card-header">
              <span class="title">任务队列</span>
              <el-button @click="refreshTasks" :loading="tasksLoading" circle size="small">
                <el-icon><Refresh /></el-icon>
              </el-button>
            </div>
          </template>
          <div class="task-panel">
            <!-- 任务统计 -->
            <el-descriptions :column="4" border class="task-stats">
              <el-descriptions-item label="总任务数">{{ taskStats.total_tasks || 0 }}</el-descriptions-item>
              <el-descriptions-item label="运行中">{{ taskStats.running_tasks || 0 }}</el-descriptions-item>
              <el-descriptions-item label="待执行">{{ taskStats.pending_tasks || 0 }}</el-descriptions-item>
              <el-descriptions-item label="成功率">
                <el-tag :type="taskStats.success_rate >= 90 ? 'success' : taskStats.success_rate >= 70 ? 'warning' : 'danger'">
                  {{ taskStats.success_rate || 0 }}%
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>

            <!-- 任务列表 -->
            <div class="task-list">
              <el-table :data="taskList" stripe style="width: 100%">
                <el-table-column prop="name" label="任务名称" min-width="150" />
                <el-table-column prop="status" label="状态" width="100">
                  <template #default="scope">
                    <el-tag :type="getTaskStatusType(scope.row.status)" size="small">
                      {{ getTaskStatusText(scope.row.status) }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="执行时间" min-width="200">
                  <template #default="scope">
                    <div v-if="scope.row.status === 'running' && scope.row.start_time">
                      <span class="time-label">开始:</span>
                      <span class="time-value">{{ formatDateTime(scope.row.start_time) }}</span>
                    </div>
                    <div v-else-if="scope.row.next_run_time">
                      <span class="time-label">下次:</span>
                      <span class="time-value">{{ formatDateTime(scope.row.next_run_time) }}</span>
                      <span class="countdown">({{ formatCountdown(scope.row.next_run_time) }})</span>
                    </div>
                    <div v-else>-</div>
                  </template>
                </el-table-column>
                <el-table-column label="Cron 表达式" width="150">
                  <template #default="scope">
                    <span v-if="scope.row.cron_expression" class="cron-text">{{ scope.row.cron_expression }}</span>
                    <span v-else class="cron-text">手动执行</span>
                  </template>
                </el-table-column>
                <el-table-column label="统计" width="150">
                  <template #default="scope">
                    <span class="stat-text">
                      总：{{ scope.row.total_runs }} | 
                      成功：{{ scope.row.success_runs }} | 
                      失败：{{ scope.row.failed_runs }}
                    </span>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </div>
        </el-card>
      </div>
    </el-card>

    <!-- MCP Server 详情对话框 -->
    <el-dialog
      v-model="mcpDialogVisible"
      title="MCP Server 状态"
      width="900px"
      :close-on-click-modal="false"
    >
      <el-table :data="mcpServers" style="width: 100%" stripe>
        <el-table-column prop="name" label="名称" width="150" />
        <el-table-column prop="port" label="端口" width="100" />
        <el-table-column prop="pid" label="PID" width="100" />
        <el-table-column label="状态" width="120">
          <template #default="scope">
            <el-tag :type="scope.row.running ? 'success' : 'danger'">
              {{ scope.row.running ? '运行中' : '已停止' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="command" label="启动命令" min-width="300" />
      </el-table>
      
      <template #footer>
        <el-button @click="mcpDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="refreshMcpFromDialog" :loading="mcpRefreshing">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Refresh,
  Connection,
  Monitor,
  DataBoard,
  VideoPlay,
  CircleCheck,
  CircleClose
} from '@element-plus/icons-vue'
import axios from 'axios'
import wsService from '@/services/websocket'
import { getMcpServersStatus } from '@/api/mcp'

// 从环境变量获取 API 基础 URL
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// WebSocket 取消订阅函数
let wsUnsubscribe = null

// 加载状态
const loading = ref(false)
const controlling = ref(false)
const starting = ref(false)

// 系统状态（真实数据）
const redisStatus = ref({ status: 'stopped' })
const apiStatus = ref({ status: 'stopped' })
const celeryStatus = ref({ status: 'stopped' })

// MCP Server 状态
const mcpStatus = ref({
  enabled: true,
  running: 0,
  total: 0
})

const mcpServers = ref([])
const mcpDialogVisible = ref(false)
const mcpRefreshing = ref(false)

// 系统状态计算
const systemStatusColor = computed(() => {
  if (redisStatus.value.status === 'running' && 
      apiStatus.value.status === 'running' && 
      celeryStatus.value.status === 'running') {
    return '#67C23A'
  }
  return '#F56C6C'
})

const systemStatusIcon = computed(() => {
  if (redisStatus.value.status === 'running' && 
      apiStatus.value.status === 'running' && 
      celeryStatus.value.status === 'running') {
    return CircleCheck
  }
  return CircleClose
})

const systemStatusText = computed(() => {
  if (redisStatus.value.status === 'running' && 
      apiStatus.value.status === 'running' && 
      celeryStatus.value.status === 'running') {
    return '正常'
  }
  return '异常'
})

// 获取各服务颜色
const getRedisColor = () => redisStatus.value.status === 'running' ? '#67C23A' : '#F56C6C'
const getApiColor = () => apiStatus.value.status === 'running' ? '#409EFF' : '#F56C6C'
const getCeleryColor = () => celeryStatus.value.status === 'running' ? '#E6A23C' : '#F56C6C'

const getMcpColor = () => {
  if (!mcpStatus.value.enabled) return '#909399'  // 灰色 - 未启用
  if (mcpStatus.value.running === mcpStatus.value.total && mcpStatus.value.total > 0) return '#67C23A'  // 绿色 - 全部运行
  if (mcpStatus.value.running > 0) return '#E6A23C'  // 橙色 - 部分运行
  return '#F56C6C'  // 红色 - 全部停止
}

// 系统资源
const cpuUsage = ref(25.5)
const memoryUsage = ref(2048)
const memoryTotal = ref(8192)
const diskUsage = ref(45.2)

const cpuColor = computed(() => {
  if (cpuUsage.value > 80) return '#F56C6C'
  if (cpuUsage.value > 50) return '#E6A23C'
  return '#67C23A'
})

const memoryPercentage = computed(() => {
  return Math.round((memoryUsage.value / memoryTotal.value) * 100)
})

const memoryColor = computed(() => {
  if (memoryPercentage.value > 80) return '#F56C6C'
  if (memoryPercentage.value > 50) return '#E6A23C'
  return '#67C23A'
})

const memoryFormat = (percentage) => `${memoryUsage.value} MB / ${memoryTotal.value} MB`

const diskColor = computed(() => {
  if (diskUsage.value > 80) return '#F56C6C'
  if (diskUsage.value > 50) return '#E6A23C'
  return '#67C23A'
})

const diskFormat = (percentage) => `${percentage}% 已使用`

// 任务列表
const taskList = ref([])
const taskStats = ref({
  total_tasks: 0,
  running_tasks: 0,
  pending_tasks: 0,
  success_rate: 0
})
const tasksLoading = ref(false)

// 获取系统状态
const getSystemStatus = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/system/status`)
    const services = response.data.services
    
    redisStatus.value = services.redis
    apiStatus.value = services.api
    celeryStatus.value = services.celery
  } catch (error) {
    console.error('获取系统状态失败:', error)
    // 如果 API 不可用，设置所有服务为停止状态
    redisStatus.value = { status: 'stopped', error: '无法连接' }
    apiStatus.value = { status: 'stopped', error: '无法连接' }
    celeryStatus.value = { status: 'stopped', error: '无法连接' }
  }
}

// 获取任务列表
const getTaskList = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/tasks/list`)
    taskList.value = response.data
    
    // 获取统计信息
    const statsResponse = await axios.get(`${API_BASE}/api/tasks/stats/summary`)
    taskStats.value = statsResponse.data
  } catch (error) {
    console.error('获取任务列表失败:', error)
  }
}

// 刷新任务列表
const refreshTasks = async () => {
  tasksLoading.value = true
  try {
    await getTaskList()
    ElMessage.success('任务列表已更新')
  } catch (error) {
    ElMessage.error('刷新失败：' + error.message)
  } finally {
    tasksLoading.value = false
  }
}

// 控制服务
const controlService = async (service, action) => {
  controlling.value = true
  try {
    const actionText = {
      'start': '启动',
      'stop': '停止',
      'restart': '重启'
    }[action]
    
    const response = await axios.post(`${API_BASE}/api/system/control`, {
      action: action
    }, {
      params: { service }
    })
    
    if (response.data.success) {
      ElMessage.success(`${actionText}${service === 'api' ? 'API 服务' : 'Celery Worker'}${response.data.message}`)
      await getSystemStatus()
    } else {
      ElMessage.error(response.data.message)
    }
  } catch (error) {
    ElMessage.error(`${actionText}失败：${error.message}`)
  } finally {
    controlling.value = false
  }
}

// 刷新所有状态
const refreshAll = async () => {
  loading.value = true
  try {
    await Promise.all([
      getSystemStatus(),
      getTaskList(),
      getMcpStatus()
    ])
    ElMessage.success('状态已更新')
  } catch (error) {
    ElMessage.error('刷新失败：' + error.message)
  } finally {
    loading.value = false
  }
}

// 获取任务时间戳
const getTaskTimestamp = (task) => {
  if (task.status === 'running' && task.start_time) {
    return formatDate(task.start_time)
  } else if (task.next_run_time) {
    return `计划：${formatDate(task.next_run_time)}`
  }
  return '-'
}

// 获取任务时间轴颜色
const getTaskTimelineColor = (task) => {
  if (task.status === 'running') return '#409EFF'
  if (task.enabled) return '#67C23A'
  return '#909399'
}

// 获取任务时间轴图标
const getTaskTimelineIcon = (task) => {
  if (task.status === 'running') return 'VideoPlay'
  if (task.enabled) return 'Timer'
  return 'VideoPause'
}

// 格式化日期
const formatDate = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// 格式化日期时间（简洁版）
const formatDateTime = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 格式化倒计时
const formatCountdown = (dateString) => {
  if (!dateString) return ''
  const target = new Date(dateString)
  const now = new Date()
  const diff = target - now
  
  if (diff <= 0) return '即将执行'
  
  const minutes = Math.floor(diff / 60000)
  const seconds = Math.floor((diff % 60000) / 1000)
  
  if (minutes > 60) {
    const hours = Math.floor(minutes / 60)
    const mins = minutes % 60
    return `${hours}小时${mins}分钟后`
  }
  return `${minutes}分${seconds}秒后`
}

// 格式化间隔
const formatInterval = (seconds) => {
  if (!seconds) return '一次性'
  if (seconds < 60) return `${seconds}秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}分钟`
  return `${Math.floor(seconds / 3600)}小时`
}

// 获取任务类型文本
const getTaskTypeText = (taskType) => {
  const typeMap = {
    'news_stock': '个股新闻采集',
    'news_sector': '行业新闻采集',
    'news_market': '市场新闻采集',
    'sentiment_analysis': '情绪分析'
  }
  return typeMap[taskType] || taskType
}

// 获取任务状态类型
const getTaskStatusType = (status) => {
  switch (status) {
    case 'success': return 'success'
    case 'failed': return 'danger'
    case 'running': return 'warning'
    case 'pending': return 'info'
    case 'stopped': return 'info'
    default: return 'info'
  }
}

// 获取任务状态文本
const getTaskStatusText = (status) => {
  switch (status) {
    case 'success': return '成功'
    case 'failed': return '失败'
    case 'running': return '运行中'
    case 'pending': return '等待中'
    case 'stopped': return '已停止'
    default: return status
  }
}

// ==================== MCP Server 相关方法 ====================

/**
 * 获取 MCP Server 状态
 */
const getMcpStatus = async () => {
  try {
    const res = await getMcpServersStatus()
    if (res.success) {
      mcpStatus.value = {
        enabled: res.enabled,
        running: res.running,
        total: res.total
      }
      mcpServers.value = res.servers || []
    }
  } catch (error) {
    console.error('获取 MCP 状态失败:', error)
    ElMessage.error('获取 MCP Server 状态失败')
  }
}

/**
 * 刷新 MCP 状态
 */
const refreshMcp = async () => {
  mcpRefreshing.value = true
  try {
    await getMcpStatus()
    ElMessage.success('MCP 状态已更新')
  } finally {
    mcpRefreshing.value = false
  }
}

/**
 * 显示 MCP 详情
 */
const showMcpDetail = () => {
  getMcpStatus()
  mcpDialogVisible.value = true
}

/**
 * 从对话框刷新
 */
const refreshMcpFromDialog = async () => {
  await refreshMcp()
}

// ==================== 系统相关方法 ====================

// 定时更新
let updateInterval = null
onMounted(() => {
  // 初始化 WebSocket 连接
  initWebSocket()
  
  // 立即获取一次数据
  getSystemStatus()
  getTaskList()
  getMcpStatus()
  
  // 每 5 秒更新一次系统状态（作为 WebSocket 的备份）
  updateInterval = setInterval(() => {
    getSystemStatus()
    getTaskList()
    
    // 模拟系统资源更新
    cpuUsage.value = Math.round((Math.random() * 40 + 20) * 10) / 10
    memoryUsage.value = Math.round(Math.random() * 2000 + 1500)
    diskUsage.value = Math.round((Math.random() * 20 + 40) * 10) / 10
  }, 5000)
})

/**
 * 初始化 WebSocket 连接
 */
const initWebSocket = () => {
  // 连接 WebSocket 服务器（添加时间戳避免缓存）
  const wsUrl = `${API_BASE}?t=${Date.now()}`
  wsService.connect(wsUrl, 'monitor-page')
  
  // 订阅任务频道
  wsUnsubscribe = wsService.subscribe('tasks', handleTaskEvent)
  
  // 监听全局事件
  wsService.subscribe('*', handleGlobalEvent)
}

/**
 * 处理任务事件
 * @param {Object} event - 事件对象
 */
const handleTaskEvent = (event) => {
  console.log('收到任务事件:', event)
  
  const { eventType, data } = event
  
  // 根据事件类型更新数据
  if (['task_updated', 'task_status_changed'].includes(eventType)) {
    // 任务配置或状态变化，刷新任务列表
    console.log(`任务 ${data.task_name} 发生变化，刷新列表`)
    getTaskList()
  }
}

/**
 * 处理全局事件
 * @param {Object} event - 事件对象
 */
const handleGlobalEvent = (event) => {
  console.log('收到全局事件:', event)
  
  const { eventType } = event
  
  // WebSocket 连接状态变化
  if (eventType === 'connected') {
    console.log('✅ WebSocket 已连接')
  } else if (eventType === 'disconnected') {
    console.log('❌ WebSocket 已断开')
  } else if (eventType === 'error') {
    console.error('WebSocket 错误:', event)
  }
}

onUnmounted(() => {
  if (updateInterval) {
    clearInterval(updateInterval)
  }
  
  // 清理 WebSocket 连接
  if (wsUnsubscribe) {
    wsUnsubscribe()
  }
  wsService.disconnect()
})
</script>

<style scoped>
.monitor-container {
  max-width: 1400px;
  margin: 0 auto;
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.title {
  font-size: 20px;
  font-weight: bold;
}

.system-overview {
  margin-bottom: 20px;
}

.status-card {
  height: 140px;
  position: relative;
}

.status-content {
  display: flex;
  align-items: center;
  gap: 15px;
}

.status-text {
  flex: 1;
}

.status-text-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.status-label {
  font-size: 14px;
  color: #909399;
  margin-bottom: 8px;
}

.status-value {
  font-size: 20px;
  font-weight: bold;
}

.status-sub {
  font-size: 12px;
  color: #909399;
}

.service-controls {
  position: absolute;
  bottom: 15px;
  right: 15px;
  display: flex;
  gap: 5px;
}

.start-buttons {
  display: flex;
  gap: 10px;
}

.service-details {
  margin-top: 20px;
}

.resource-panel {
  padding: 10px;
}

.mt-4 {
  margin-top: 20px;
}

.task-panel {
  padding: 10px;
}

.task-stats {
  margin-bottom: 20px;
}

.task-list {
  margin-top: 10px;
}

.time-label {
  color: #909399;
  margin-right: 5px;
}

.time-value {
  color: #303133;
  font-weight: 500;
}

.countdown {
  color: #409EFF;
  margin-left: 5px;
  font-size: 12px;
}

.stat-text {
  color: #606266;
  font-size: 13px;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-left: 10px;
}

:deep(.el-tabs__header) {
  margin-bottom: 20px;
}

:deep(.el-descriptions__label) {
  width: 120px;
}
</style>
