<template>
  <div class="collector-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">📰 新闻采集管理</span>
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
          启动采集
        </el-button>

        <el-button
          v-else
          type="danger"
          size="large"
          @click="handleStop"
        >
          <el-icon><VideoPause /></el-icon>
          停止采集
        </el-button>

        <el-button
          type="success"
          size="large"
          @click="handleCollectNow"
          :disabled="!isRunning && stockCodes.length === 0"
        >
          <el-icon><Refresh /></el-icon>
          立即采集
        </el-button>

        <el-button size="large" @click="showConfigDialog = true">
          <el-icon><Setting /></el-icon>
          配置
        </el-button>
      </div>

      <!-- 监控股票列表 -->
      <div class="stock-section">
        <div class="section-title">
          <el-icon><Grid /></el-icon>
          监控股票列表
        </div>

        <el-empty v-if="stockCodes.length === 0" description="暂无监控股票" />

        <el-tag
          v-else
          v-for="code in stockCodes"
          :key="code"
          closable
          @close="removeStock(code)"
          class="stock-tag"
        >
          {{ code }}
        </el-tag>

        <el-button
          v-if="isRunning"
          class="add-stock-btn"
          @click="showAddStock = true"
          circle
        >
          <el-icon><Plus /></el-icon>
        </el-button>
      </div>

      <!-- 最近任务 -->
      <div class="task-section">
        <div class="section-title">
          <el-icon><List /></el-icon>
          最近任务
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
                <span>任务 ID: {{ task.task_id.substring(0, 8) }}...</span>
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

        <el-empty v-if="recentTasks.length === 0" description="暂无任务记录" />
      </div>
    </el-card>

    <!-- 启动对话框 -->
    <el-dialog
      v-model="showStartDialog"
      title="启动新闻采集"
      width="500px"
    >
      <el-form :model="startForm" label-width="120px">
        <el-form-item label="股票代码列表" required>
          <el-select
            v-model="startForm.stock_codes"
            multiple
            filterable
            allow-create
            default-first-option
            placeholder="输入股票代码，按回车添加"
            style="width: 100%"
          >
            <el-option label="贵州茅台 - 600519" value="600519" />
            <el-option label="宁德时代 - 300750" value="300750" />
            <el-option label="腾讯控股 - 00700" value="00700" />
            <el-option label="阿里巴巴 - 09988" value="09988" />
          </el-select>
        </el-form-item>
        <el-form-item label="立即执行一次">
          <el-switch v-model="startForm.immediate" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showStartDialog = false">取消</el-button>
        <el-button type="primary" @click="handleStart">确定</el-button>
      </template>
    </el-dialog>

    <!-- 配置对话框 -->
    <el-dialog
      v-model="showConfigDialog"
      title="采集配置"
      width="500px"
    >
      <el-form :model="configForm" label-width="140px">
        <el-form-item label="批量采集数量">
          <el-input-number
            v-model="configForm.batch_size"
            :min="1"
            :max="100"
          />
        </el-form-item>
        <el-form-item label="请求间隔 (秒)">
          <el-input-number
            v-model="configForm.delay_between_requests"
            :min="0"
            :max="60"
          />
        </el-form-item>
        <el-form-item label="最大重试次数">
          <el-input-number
            v-model="configForm.max_retries"
            :min="0"
            :max="10"
          />
        </el-form-item>
        <el-form-item label="定时任务间隔 (秒)">
          <el-input-number
            v-model="configForm.schedule_interval"
            :min="60"
            :max="86400"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showConfigDialog = false">取消</el-button>
        <el-button type="primary" @click="handleUpdateConfig">保存</el-button>
      </template>
    </el-dialog>

    <!-- 添加股票对话框 -->
    <el-dialog
      v-model="showAddStock"
      title="添加股票"
      width="400px"
    >
      <el-input
        v-model="newStockCode"
        placeholder="输入股票代码"
        @keyup.enter="handleAddStock"
      />

      <template #footer>
        <el-button @click="showAddStock = false">取消</el-button>
        <el-button type="primary" @click="handleAddStock">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useCollectorStore } from '@/stores/collector'
import {
  startCollector,
  stopCollector,
  collectNow,
  updateCollectorConfig
} from '@/api/collector'

const collectorStore = useCollectorStore()

// 计算属性
const isRunning = computed(() => collectorStore.isRunning)
const status = computed(() => collectorStore.status)
const uptime = computed(() => collectorStore.uptime)
const totalNewsCollected = computed(() => collectorStore.totalNewsCollected)
const stockCodes = computed(() => status.value.stock_codes || [])
const config = computed(() => status.value.config || {})

// 对话框控制
const showStartDialog = ref(false)
const showConfigDialog = ref(false)
const showAddStock = ref(false)
const newStockCode = ref('')

// 启动表单
const startForm = ref({
  stock_codes: [],
  immediate: true
})

// 配置表单
const configForm = ref({
  batch_size: 10,
  delay_between_requests: 1,
  max_retries: 3,
  schedule_interval: 3600
})

// 最近任务（模拟数据，实际应该从 API 获取）
const recentTasks = ref([])

// 方法
const handleStart = async () => {
  try {
    const result = await startCollector(startForm.value)
    ElMessage.success(result.message)
    showStartDialog.value = false
    collectorStore.fetchStatus()
  } catch (error) {
    console.error('启动失败:', error)
  }
}

const handleStop = async () => {
  try {
    await ElMessageBox.confirm('确定要停止新闻采集吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })

    const result = await stopCollector()
    ElMessage.success(result.message)
    collectorStore.fetchStatus()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('停止失败:', error)
    }
  }
}

const handleCollectNow = async () => {
  try {
    const result = await collectNow()
    ElMessage.success(result.message)
    
    // 添加到任务列表
    if (result.task_id) {
      recentTasks.value.unshift({
        task_id: result.task_id,
        status: 'running',
        updated_at: new Date().toISOString(),
        news_count: 0
      })
    }
  } catch (error) {
    console.error('采集失败:', error)
  }
}

const handleUpdateConfig = async () => {
  try {
    const result = await updateCollectorConfig(configForm.value)
    ElMessage.success(result.message)
    showConfigDialog.value = false
    collectorStore.fetchStatus()
  } catch (error) {
    console.error('更新配置失败:', error)
  }
}

const removeStock = async (code) => {
  // TODO: 实现从服务中移除股票
  ElMessage.info(`移除股票 ${code}（功能待实现）`)
}

const handleAddStock = async () => {
  if (!newStockCode.value) {
    ElMessage.warning('请输入股票代码')
    return
  }

  // TODO: 实现添加股票到服务
  ElMessage.info(`添加股票 ${newStockCode.value}（功能待实现）`)
  showAddStock.value = false
  newStockCode.value = ''
}

const getTaskType = (status) => {
  const typeMap = {
    running: 'warning',
    success: 'success',
    failed: 'danger'
  }
  return typeMap[status] || 'info'
}

const getTaskStatusText = (status) => {
  const textMap = {
    running: '执行中',
    success: '成功',
    failed: '失败'
  }
  return textMap[status] || '未知'
}

// 生命周期
onMounted(() => {
  collectorStore.fetchStatus()
  collectorStore.connectWebSocket()
  
  // 初始化配置表单
  if (config.value) {
    configForm.value = {
      ...configForm.value,
      ...config.value
    }
  }
})

onUnmounted(() => {
  collectorStore.disconnectWebSocket()
})
</script>

<style scoped>
.collector-container {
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

.status-cards {
  margin-bottom: 30px;
  padding: 20px 0;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  color: #fff;
}

.status-cards :deep(.el-statistic__head) {
  color: rgba(255, 255, 255, 0.8);
}

.status-cards :deep(.el-statistic__content) {
  color: #fff;
}

.control-panel {
  display: flex;
  gap: 10px;
  margin-bottom: 30px;
  padding: 20px 0;
  border-bottom: 1px solid #ebeef5;
}

.stock-section {
  margin-bottom: 30px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 15px;
  color: #303133;
}

.stock-tag {
  margin-right: 10px;
  margin-bottom: 10px;
}

.add-stock-btn {
  margin-left: 5px;
}

.task-section {
  margin-top: 30px;
}

.task-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.task-detail {
  margin-top: 8px;
  font-size: 14px;
  color: #606266;
}

.task-error {
  margin-top: 8px;
  font-size: 14px;
  color: #f56c6c;
}
</style>
