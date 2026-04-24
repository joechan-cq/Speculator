<template>
  <div class="collector-service-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">采集服务监控</span>
          <el-tag :type="status.is_running ? 'success' : 'info'" size="large">
            <el-icon><component :is="status.is_running ? 'VideoPlay' : 'VideoPause'" /></el-icon>
            {{ status.is_running ? '自动运行中' : '未运行' }}
          </el-tag>
        </div>
      </template>

      <!-- 服务状态概览 -->
      <el-row :gutter="20" class="status-cards">
        <el-col :span="6">
          <el-statistic title="启用任务数" :value="status.enabled_tasks_count">
            <template #suffix>
              <el-icon><Setting /></el-icon>
            </template>
          </el-statistic>
        </el-col>
        <el-col :span="6">
          <el-statistic title="运行中任务" :value="status.running_tasks_count">
            <template #suffix>
              <el-icon><VideoPlay /></el-icon>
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
          <el-statistic title="采集新闻数" :value="status.total_collected">
            <template #suffix>
              <el-icon><DataLine /></el-icon>
            </template>
          </el-statistic>
        </el-col>
      </el-row>

      <!-- 控制按钮 -->
      <div class="control-panel">
        <el-button
          type="primary"
          size="large"
          @click="handleCollectNow"
          :loading="collecting"
        >
          <el-icon><Document /></el-icon>
          {{ collecting ? '采集中...' : '立即采集' }}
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
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPlay, VideoPause, Timer, Document, DataLine, Warning, List, Setting } from '@element-plus/icons-vue'
import axios from 'axios'

// 服务状态
const status = reactive({
  is_running: false,
  enabled_tasks_count: 0,
  running_tasks_count: 0,
  total_tasks_count: 0,
  total_runs: 0,
  total_collected: 0,
  success_rate: 0,
  last_run: null
})

const recentTasks = ref([])
const runningTasks = ref([])
const collecting = ref(false)

// 加载服务状态
const loadStatus = async () => {
  try {
    const res = await axios.get('/api/collector/status')
    Object.assign(status, res.data)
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

// 立即采集
const handleCollectNow = async () => {
  try {
    collecting.value = true
    const res = await axios.post('/api/collector/collect-now')
    ElMessage.success(res.data.message || '采集完成')
    await loadStatus()
    await loadRecentTasks()
  } catch (error) {
    ElMessage.error('采集失败：' + error.response?.data?.detail || error.message)
  } finally {
    collecting.value = false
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
const formatDateTime = (dateTime) => {
  if (!dateTime) return '-'
  const date = new Date(dateTime)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 格式化运行时间
const formatRunningTime = (startTime) => {
  if (!startTime) return '-'
  const start = new Date(startTime)
  const now = new Date()
  const diff = Math.floor((now - start) / 1000) // 秒数
  
  if (diff < 60) return `${diff}秒`
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟`
  return `${Math.floor(diff / 3600)}小时${Math.floor((diff % 3600) / 60)}分钟`
}

// 定时刷新
let refreshInterval = null
onMounted(() => {
  loadStatus()
  loadRecentTasks()
  loadRunningTasks()
  
  // 每 10 秒刷新一次状态
  refreshInterval = setInterval(() => {
    loadStatus()
    loadRunningTasks()
  }, 10000)
})

onUnmounted(() => {
  if (refreshInterval) {
    clearInterval(refreshInterval)
  }
})
</script>

<style scoped lang="scss">
.collector-service-container {
  padding: 20px;
}

.box-card {
  margin-bottom: 20px;
}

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
  margin-bottom: 20px;
  
  .el-statistic {
    background: #f5f7fa;
    padding: 15px;
    border-radius: 4px;
  }
}

.control-panel {
  margin-bottom: 20px;
  display: flex;
  gap: 10px;
}

.recent-section,
.running-section {
  margin-top: 20px;
  
  .section-title {
    font-size: 16px;
    font-weight: bold;
    margin-bottom: 15px;
    display: flex;
    align-items: center;
    gap: 8px;
  }
}

.task-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.task-detail {
  font-size: 13px;
  color: #606266;
  margin-top: 5px;
}

.task-error {
  font-size: 13px;
  color: #f56c6c;
  margin-top: 5px;
}
</style>
