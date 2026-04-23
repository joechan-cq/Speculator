<template>
  <div class="collector-service-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">采集服务监控</span>
          <el-tag :type="isRunning ? 'success' : 'info'" size="large">
            <el-icon><component :is="isRunning ? 'VideoPlay' : 'VideoPause'" /></el-icon>
            {{ isRunning ? '运行中' : '已停止' }}
          </el-tag>
        </div>
      </template>

      <!-- 服务状态概览 -->
      <el-row :gutter="20" class="status-cards">
        <el-col :span="6">
          <el-statistic title="运行时长" :value="uptime">
            <template #suffix>
              <el-icon><Timer /></el-icon>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="采集次数" :value="status.total_runs">
            <template #suffix>
              <el-icon><Document /></el-icon>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="采集新闻数" :value="totalNewsCollected">
            <template #suffix>
              <el-icon><DataLine /></el-icon>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="错误次数" :value="status.total_errors">
            <template #suffix>
              <el-icon><Warning /></el-icon>
            </template>
          </el-statistic>
        </el-col>
      </el-row>

      <!-- 控制按钮 -->
      <div class="control-panel">
        <el-button
          v-if="!isRunning"
          type="primary"
          size="large"
          @click="showStartDialog = true"
        >
          <el-icon><VideoPlay /></el-icon>
          启动采集服务
        </el-button>

        <el-button
          v-else
          type="danger"
          size="large"
          @click="handleStop"
        >
          <el-icon><VideoPause /></el-icon>
          停止采集服务
        </el-button>

        <el-button 
          size="large" 
          @click="$router.push('/collector-tasks')"
        >
          <el-icon><Setting /></el-icon>
          管理采集任务
        </el-button>
      </div>

      <!-- 最近采集记录 -->
      <div class="recent-section">
        <div class="section-title">
          <el-icon><List /></el-icon>
          最近采集记录
        </div>

        <el-timeline>
          <el-timeline-item
            v-for="task in recentTasks"
            :key="task.task_id"
            :timestamp="task.updated_at"
            placement="top"
            :type="getTaskType(task.status)"
          >
            <el-card>
              <div class="task-item">
                <span>任务：{{ task.task_name || task.task_id.substring(0, 8) + '...' }}</span>
                <el-tag :type="getTaskType(task.status)" size="small">
                  {{ getTaskStatusText(task.status) }}
                </el-tag>
              </div>
              <div v-if="task.news_count" class="task-detail">
                采集新闻：{{ task.news_count }} 条
              </div>
              <div v-if="task.error" class="task-error">
                错误：{{ task.error }}
              </div>
            </el-card>
          </el-timeline-item>
        </el-timeline>

        <el-empty v-if="recentTasks.length === 0" description="暂无采集记录" />
      </div>

      <!-- 运行中任务 -->
      <div class="running-section" v-if="runningTasks.length > 0">
        <div class="section-title">
          <el-icon><VideoPlay /></el-icon>
          运行中任务
        </div>

        <el-table :data="runningTasks" stripe style="width: 100%">
          <el-table-column prop="name" label="任务名称" min-width="150" />
          <el-table-column prop="task_type" label="类型" width="100">
            <template #default="{ row }">
              <el-tag :type="getTypeTag(row.task_type)" size="small">
                {{ getTypeLabel(row.task_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="target_name" label="目标" min-width="150" />
          <el-table-column label="开始时间" width="180">
            <template #default="{ row }">
              {{ formatDateTime(row.start_time) }}
            </template>
          </el-table-column>
          <el-table-column label="运行时长" width="100">
            <template #default="{ row }">
              {{ formatRunningTime(row.start_time) }}
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 启动配置对话框 -->
      <el-dialog
        v-model="showStartDialog"
        title="启动采集服务"
        width="400px"
      >
        <el-alert
          title="提示"
          type="info"
          :closable="false"
          show-icon
          class="start-hint"
        >
          启动采集服务后，系统将按照任务配置自动执行新闻采集任务。
          <br><br>
          请确保已在<b>采集任务管理</b>页面配置好采集任务。
        </el-alert>

        <template #footer>
          <el-button @click="showStartDialog = false">取消</el-button>
          <el-button type="primary" @click="handleStart">启动</el-button>
        </template>
      </el-dialog>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { VideoPlay, VideoPause, Timer, Document, DataLine, Warning, List, Setting } from '@element-plus/icons-vue'
import axios from 'axios'

// 服务状态
const isRunning = ref(false)
const status = ref({
  total_runs: 0,
  total_news: 0,
  total_errors: 0,
  start_time: null
})

const recentTasks = ref([])
const runningTasks = ref([])
const showStartDialog = ref(false)

// 计算属性
const uptime = computed(() => {
  if (!status.value.start_time) return 0
  const start = new Date(status.value.start_time)
  const now = new Date()
  const diff = Math.floor((now - start) / 1000) // 秒数
  return diff
})

const totalNewsCollected = computed(() => {
  return status.value.total_collected || 0
})

// 加载服务状态
const loadStatus = async () => {
  try {
    const res = await axios.get('/api/collector/status')
    isRunning.value = res.data.is_running
    status.value = res.data
  } catch (error) {
    console.error('加载状态失败:', error)
  }
}

// 加载最近任务
const loadRecentTasks = async () => {
  try {
    const res = await axios.get('/api/collector-tasks/recent')
    recentTasks.value = res.data.tasks || []
  } catch (error) {
    console.error('加载最近任务失败:', error)
  }
}

// 加载运行中任务
const loadRunningTasks = async () => {
  try {
    const res = await axios.get('/api/tasks/list')
    runningTasks.value = (res.data.tasks || []).filter(task => task.is_running)
  } catch (error) {
    console.error('加载运行中任务失败:', error)
  }
}

// 启动服务
const handleStart = async () => {
  try {
    await axios.post('/api/collector/start')
    ElMessage.success('采集服务已启动')
    showStartDialog.value = false
    loadStatus()
  } catch (error) {
    ElMessage.error('启动失败：' + error.response?.data?.detail || error.message)
  }
}

// 停止服务
const handleStop = async () => {
  try {
    await ElMessageBox.confirm('确定要停止采集服务吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await axios.post('/api/collector/stop')
    ElMessage.success('采集服务已停止')
    loadStatus()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('停止失败：' + error.response?.data?.detail || error.message)
    }
  }
}

// 获取任务状态文本
const getTaskStatusText = (status) => {
  const map = {
    'pending': '等待中',
    'running': '运行中',
    'success': '成功',
    'failed': '失败'
  }
  return map[status] || status
}

// 获取任务类型
const getTaskType = (status) => {
  const map = {
    'pending': 'info',
    'running': 'warning',
    'success': 'success',
    'failed': 'danger'
  }
  return map[status] || 'info'
}

// 获取类型标签
const getTypeTag = (type) => {
  const map = {
    'stock': '',
    'sector': 'warning',
    'market': 'success'
  }
  return map[type] || ''
}

// 获取类型文本
const getTypeLabel = (type) => {
  const map = {
    'stock': '个股',
    'sector': '板块',
    'market': '市场'
  }
  return map[type] || type
}

// 格式化日期时间
const formatDateTime = (datetimeStr) => {
  if (!datetimeStr) return '-'
  try {
    const date = new Date(datetimeStr)
    return date.toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    })
  } catch (e) {
    return datetimeStr
  }
}

// 格式化运行时长
const formatRunningTime = (startTime) => {
  if (!startTime) return '-'
  const start = new Date(startTime)
  const now = new Date()
  const diff = Math.floor((now - start) / 1000) // 秒数
  if (diff < 60) return `${diff}秒`
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟`
  return `${(diff / 3600).toFixed(1)}小时`
}

// 定时刷新
let refreshTimer = null
onMounted(() => {
  loadStatus()
  loadRecentTasks()
  loadRunningTasks()
  refreshTimer = setInterval(() => {
    loadStatus()
    loadRecentTasks()
    loadRunningTasks()
  }, 5000) // 每 5 秒刷新一次
})

onUnmounted(() => {
  if (refreshTimer) {
    clearInterval(refreshTimer)
  }
})
</script>

<style scoped lang="scss">
.collector-service-container {
  padding: 20px;

  .box-card {
    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;

      .title {
        font-size: 18px;
        font-weight: bold;
      }
    }

    .status-cards {
      margin-bottom: 30px;
      padding: 20px 0;
      background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      border-radius: 8px;
      color: #fff;

      :deep(.el-statistic) {
        .el-statistic__title {
          color: rgba(255, 255, 255, 0.8);
        }
        .el-statistic__content {
          color: #fff;
          font-weight: bold;
        }
      }
    }

    .control-panel {
      display: flex;
      gap: 12px;
      margin-bottom: 30px;
      padding: 20px;
      background-color: #f5f7fa;
      border-radius: 8px;
    }

    .recent-section {
      .section-title {
        font-size: 16px;
        font-weight: bold;
        margin-bottom: 16px;
        display: flex;
        align-items: center;
        gap: 8px;
      }

      .task-item {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
      }

      .task-detail {
        font-size: 13px;
        color: #67c23a;
      }

      .task-error {
        font-size: 13px;
        color: #f56c6c;
      }
    }

    .running-section {
      margin-top: 30px;

      .section-title {
        font-size: 16px;
        font-weight: bold;
        margin-bottom: 16px;
        display: flex;
        align-items: center;
        gap: 8px;
        color: #67c23a;
      }
    }

    .start-hint {
      margin-bottom: 20px;
    }
  }
}
</style>
