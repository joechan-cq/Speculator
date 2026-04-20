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

      <!-- 服务详情 -->
      <div class="service-details">
        <el-tabs v-model="activeTab">
          <!-- 新闻采集服务 -->
          <el-tab-pane label="新闻采集服务" name="collector">
            <div class="service-panel">
              <el-descriptions title="服务信息" :column="2" border>
                <el-descriptions-item label="服务名称">Collector Service</el-descriptions-item>
                <el-descriptions-item label="运行状态">
                  <el-tag :type="collectorStatus.status === 'running' ? 'success' : 'info'" size="large">
                    {{ collectorStatus.status === 'running' ? '运行中' : '已停止' }}
                  </el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="启动时间">{{ collectorStatus.started_at || '-' }}</el-descriptions-item>
                <el-descriptions-item label="运行时长">
                  <el-statistic :value="collectorUptime" format="DD 天 HH 时 mm 分 ss 秒" />
                </el-descriptions-item>
                <el-descriptions-item label="总运行次数">{{ collectorStatus.total_runs }}</el-descriptions-item>
                <el-descriptions-item label="总采集新闻数">{{ collectorTotalNews }}</el-descriptions-item>
                <el-descriptions-item label="错误次数">{{ collectorStatus.total_errors }}</el-descriptions-item>
                <el-descriptions-item label="定时任务">
                  <el-tag :type="collectorStatus.schedule_enabled ? 'success' : 'info'">
                    {{ collectorStatus.schedule_enabled ? '已启用' : '已禁用' }}
                  </el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="监控股票数" :span="2">{{ collectorStatus.stock_codes?.length || 0 }} 只</el-descriptions-item>
              </el-descriptions>

              <div class="control-buttons" v-if="collectorStatus.status !== 'running'">
                <el-button type="primary" @click="showStartCollector = true" size="large">
                  <el-icon><VideoPlay /></el-icon>
                  启动采集
                </el-button>
              </div>
              <div class="control-buttons" v-else>
                <el-button type="danger" @click="stopCollector" size="large">
                  <el-icon><VideoPause /></el-icon>
                  停止采集
                </el-button>
                <el-button type="success" @click="immediateCollect" size="large">
                  <el-icon><Download /></el-icon>
                  立即采集
                </el-button>
              </div>
            </div>
          </el-tab-pane>

          <!-- 系统资源 -->
          <el-tab-pane label="系统资源" name="resources">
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
          </el-tab-pane>

          <!-- 任务队列 -->
          <el-tab-pane label="任务队列" name="tasks">
            <div class="task-panel">
              <el-table :data="taskList" stripe>
                <el-table-column prop="task_name" label="任务名称" />
                <el-table-column prop="status" label="状态">
                  <template #default="scope">
                    <el-tag :type="getTaskStatusType(scope.row.status)">
                      {{ getTaskStatusText(scope.row.status) }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="created_at" label="创建时间" />
                <el-table-column prop="started_at" label="开始时间" />
                <el-table-column prop="completed_at" label="完成时间" />
                <el-table-column prop="result" label="结果" />
              </el-table>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-card>

    <!-- 启动采集对话框 -->
    <el-dialog v-model="showStartCollector" title="启动新闻采集" width="500px">
      <el-form :model="collectorForm" label-width="120px">
        <el-form-item label="监控股票">
          <el-input
            v-model="collectorForm.stock_codes"
            placeholder="请输入股票代码，多个用逗号分隔，如：600519,000858"
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item label="立即执行">
          <el-switch v-model="collectorForm.immediate" />
          <span class="form-tip">启动后立即执行一次采集</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showStartCollector = false">取消</el-button>
        <el-button type="primary" @click="startCollector" :loading="starting">启动</el-button>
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
  VideoPause,
  Download,
  CircleCheck,
  CircleClose
} from '@element-plus/icons-vue'
import axios from 'axios'

// 从环境变量获取 API 基础 URL
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// 加载状态
const loading = ref(false)
const controlling = ref(false)
const starting = ref(false)

// 系统状态（真实数据）
const redisStatus = ref({ status: 'stopped' })
const apiStatus = ref({ status: 'stopped' })
const celeryStatus = ref({ status: 'stopped' })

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

// 采集服务状态
const collectorStatus = ref({
  status: 'stopped',
  started_at: null,
  total_runs: 0,
  total_errors: 0,
  schedule_enabled: false,
  stock_codes: []
})

const collectorTotalNews = ref(0)
const collectorUptime = ref(0)

// 任务列表
const taskList = ref([])

// 激活的标签页
const activeTab = ref('collector')

// 启动采集对话框
const showStartCollector = ref(false)
const collectorForm = ref({
  stock_codes: '600519,000858,300750',
  immediate: true
})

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

// 获取采集服务状态
const getCollectorStatus = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector/status`)
    collectorStatus.value = response.data
    
    // 计算运行时长
    if (response.data.started_at) {
      const startTime = new Date(response.data.started_at)
      const now = new Date()
      collectorUptime.value = now - startTime
    }
    
    collectorTotalNews.value = response.data.stats?.total_news_collected || 0
  } catch (error) {
    console.error('获取采集服务状态失败:', error)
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

// 启动采集
const startCollector = async () => {
  starting.value = true
  try {
    const stockCodes = collectorForm.value.stock_codes.split(/[,,]/).map(s => s.trim()).filter(s => s)
    
    const response = await axios.post(`${API_BASE}/api/collector/start`, {
      stock_codes: stockCodes,
      immediate: collectorForm.value.immediate
    })
    
    if (response.data.success) {
      ElMessage.success(response.data.message)
      showStartCollector.value = false
      await getCollectorStatus()
    } else {
      ElMessage.error(response.data.message)
    }
  } catch (error) {
    ElMessage.error('启动失败：' + error.message)
  } finally {
    starting.value = false
  }
}

// 停止采集
const stopCollector = async () => {
  try {
    const response = await axios.post(`${API_BASE}/api/collector/stop`)
    if (response.data.success) {
      ElMessage.success('采集服务已停止')
      await getCollectorStatus()
    } else {
      ElMessage.error(response.data.message)
    }
  } catch (error) {
    ElMessage.error('停止失败：' + error.message)
  }
}

// 立即采集
const immediateCollect = async () => {
  try {
    const response = await axios.post(`${API_BASE}/api/collector/trigger`)
    if (response.data.success) {
      ElMessage.success('采集任务已触发')
      await getCollectorStatus()
    } else {
      ElMessage.error(response.data.message)
    }
  } catch (error) {
    ElMessage.error('触发失败：' + error.message)
  }
}

// 刷新所有状态
const refreshAll = async () => {
  loading.value = true
  try {
    await Promise.all([
      getSystemStatus(),
      getCollectorStatus()
    ])
    ElMessage.success('状态已更新')
  } catch (error) {
    ElMessage.error('刷新失败：' + error.message)
  } finally {
    loading.value = false
  }
}

// 获取任务状态类型
const getTaskStatusType = (status) => {
  switch (status) {
    case 'SUCCESS': return 'success'
    case 'FAILURE': return 'danger'
    case 'RUNNING': return 'warning'
    default: return 'info'
  }
}

// 获取任务状态文本
const getTaskStatusText = (status) => {
  switch (status) {
    case 'SUCCESS': return '成功'
    case 'FAILURE': return '失败'
    case 'RUNNING': return '运行中'
    case 'PENDING': return '等待中'
    default: return status
  }
}

// 定时更新
let updateInterval = null
onMounted(() => {
  getSystemStatus()
  getCollectorStatus()
  
  // 每 5 秒更新一次系统状态
  updateInterval = setInterval(() => {
    getSystemStatus()
    getCollectorStatus()
    
    // 模拟系统资源更新
    cpuUsage.value = Math.round((Math.random() * 40 + 20) * 10) / 10
    memoryUsage.value = Math.round(Math.random() * 2000 + 1500)
    diskUsage.value = Math.round((Math.random() * 20 + 40) * 10) / 10
  }, 5000)
})

onUnmounted(() => {
  if (updateInterval) {
    clearInterval(updateInterval)
  }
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

.service-panel {
  padding: 10px;
}

.control-buttons {
  margin-top: 20px;
  display: flex;
  gap: 10px;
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
