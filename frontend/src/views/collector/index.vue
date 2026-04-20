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

      <!-- 标签页切换 -->
      <el-tabs v-model="activeTab" type="border-card">
        <!-- 采集控制 -->
        <el-tab-pane label="采集控制" name="control">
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
        </el-tab-pane>

        <!-- 任务配置管理 -->
        <el-tab-pane label="任务配置" name="tasks">
          <div class="task-configs-section">
            <div class="task-header">
              <span class="section-title">采集任务列表</span>
              <el-button type="primary" @click="showCreateTaskDialog">
                <el-icon><Plus /></el-icon>
                新建任务
              </el-button>
            </div>

            <!-- 统计摘要 -->
            <div class="stats-summary" v-if="taskStats">
              <el-row :gutter="20">
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">总任务数</div>
                    <div class="stat-value">{{ taskStats.total_tasks }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">运行中</div>
                    <div class="stat-value running">{{ taskStats.running_tasks }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">采集新闻数</div>
                    <div class="stat-value">{{ taskStats.total_news }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">成功率</div>
                    <div class="stat-value" :style="{ color: getSuccessRateColor(taskStats.success_rate) }">
                      {{ taskStats.success_rate }}%
                    </div>
                  </div>
                </el-col>
              </el-row>
            </div>

            <!-- 任务列表 -->
            <el-table :data="tasks" v-loading="tasksLoading" style="width: 100%" stripe>
              <el-table-column prop="name" label="任务名称" min-width="150" />
              <el-table-column prop="task_type" label="类型" width="100">
                <template #default="{ row }">
                  <el-tag :type="getTypeTag(row.task_type)">
                    {{ getTypeLabel(row.task_type) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="target_name" label="目标" min-width="150" />
              <el-table-column prop="collection_interval" label="采集间隔" width="120">
                <template #default="{ row }">
                  {{ formatInterval(row.collection_interval) }}
                </template>
              </el-table-column>
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.enabled ? 'success' : 'info'">
                    {{ row.enabled ? '已启用' : '已禁用' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="运行状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.is_running ? 'warning' : 'info'" size="small">
                    {{ row.is_running ? '运行中' : '未运行' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="统计" width="150">
                <template #default="{ row }">
                  <div class="stats-cell">
                    <span>运行：{{ row.total_runs }}</span>
                    <span>新闻：{{ row.total_news }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="最后运行" width="180">
                <template #default="{ row }">
                  {{ row.last_run ? formatDateTime(row.last_run) : '从未' }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="280" fixed="right">
                <template #default="{ row }">
                  <div class="action-buttons">
                    <el-button 
                      size="small" 
                      type="success"
                      @click="runTask(row)"
                      :disabled="!row.enabled || row.is_running"
                    >
                      <el-icon><VideoPlay /></el-icon>
                      执行
                    </el-button>
                    <el-button 
                      size="small"
                      @click="editTask(row)"
                    >
                      <el-icon><Edit /></el-icon>
                      编辑
                    </el-button>
                    <el-button 
                      size="small" 
                      :type="row.enabled ? 'warning' : 'success'"
                      @click="toggleEnable(row)"
                    >
                      {{ row.enabled ? '禁用' : '启用' }}
                    </el-button>
                    <el-button 
                      size="small" 
                      type="danger"
                      @click="deleteTask(row)"
                    >
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-button>
                  </div>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 启动对话框 -->
    <el-dialog
      v-model="showStartDialog"
      title="启动新闻采集"
      width="500px"
    >
      <el-form :model="startForm" label-width="100px">
        <el-form-item label="监控股票">
          <el-input
            v-model="startForm.stockCodes"
            type="textarea"
            :rows="4"
            placeholder="请输入股票代码，用逗号或换行分隔，如：600519,000858"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showStartDialog = false">取消</el-button>
        <el-button type="primary" @click="handleStart" :loading="starting">启动</el-button>
      </template>
    </el-dialog>

    <!-- 添加股票对话框 -->
    <el-dialog
      v-model="showAddStock"
      title="添加监控股票"
      width="400px"
    >
      <el-input
        v-model="newStockCode"
        placeholder="请输入股票代码"
      />
      <template #footer>
        <el-button @click="showAddStock = false">取消</el-button>
        <el-button type="primary" @click="handleAddStock">添加</el-button>
      </template>
    </el-dialog>

    <!-- 配置对话框 -->
    <el-dialog
      v-model="showConfigDialog"
      title="采集配置"
      width="500px"
    >
      <el-form :model="configForm" label-width="120px">
        <el-form-item label="采集间隔（秒）">
          <el-input-number v-model="configForm.interval" :min="10" :max="3600" />
        </el-form-item>
        <el-form-item label="重试次数">
          <el-input-number v-model="configForm.retries" :min="0" :max="10" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showConfigDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSaveConfig">保存</el-button>
      </template>
    </el-dialog>

    <!-- 创建/编辑任务对话框 -->
    <el-dialog
      v-model="taskDialogVisible"
      :title="isTaskEdit ? '编辑任务' : '新建任务'"
      width="600px"
      @close="resetTaskForm"
    >
      <el-form :model="taskForm" :rules="taskRules" ref="taskFormRef" label-width="120px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="taskForm.name" placeholder="如：茅台新闻采集" />
        </el-form-item>
        
        <el-form-item label="任务类型" prop="task_type">
          <el-select v-model="taskForm.task_type" placeholder="请选择任务类型" style="width: 100%" :disabled="isTaskEdit">
            <el-option label="个股新闻" value="stock" />
            <el-option label="板块新闻" value="sector" />
            <el-option label="市场新闻" value="market" />
          </el-select>
        </el-form-item>

        <el-form-item label="任务描述" prop="description">
          <el-input 
            v-model="taskForm.description" 
            type="textarea" 
            :rows="2"
            placeholder="任务描述（可选）"
          />
        </el-form-item>

        <!-- 个股类型参数 -->
        <el-form-item 
          v-if="taskForm.task_type === 'stock'" 
          label="股票代码" 
          prop="target_code"
        >
          <el-input v-model="taskForm.target_code" placeholder="如：600519" />
        </el-form-item>

        <!-- 板块类型参数 -->
        <el-form-item 
          v-if="taskForm.task_type === 'sector'" 
          label="板块名称" 
          prop="target_name"
        >
          <el-input v-model="taskForm.target_name" placeholder="如：半导体" />
        </el-form-item>

        <el-form-item label="采集间隔（秒）" prop="collection_interval">
          <el-input-number v-model="taskForm.collection_interval" :min="60" :step="60" style="width: 100%" />
        </el-form-item>

        <el-form-item label="重试次数" prop="retry_times">
          <el-input-number v-model="taskForm.retry_times" :min="0" :max="10" style="width: 100%" />
        </el-form-item>

        <el-form-item label="重试间隔（秒）" prop="retry_interval">
          <el-input-number v-model="taskForm.retry_interval" :min="10" :step="10" style="width: 100%" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="taskDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitTaskForm" :loading="submittingTask">
          {{ isTaskEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  VideoPlay, VideoPause, Refresh, Setting, Grid, Plus, 
  List, Document, DataLine, Warning, Timer, Edit, Delete 
} from '@element-plus/icons-vue'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// 当前激活的标签页
const activeTab = ref('control')

// ===== 采集控制相关 =====
const isRunning = ref(false)
const status = ref({
  total_runs: 0,
  total_errors: 0,
  uptime: 0
})
const stockCodes = ref([])
const recentTasks = ref([])
const starting = ref(false)
const showStartDialog = ref(false)
const showAddStock = ref(false)
const showConfigDialog = ref(false)
const newStockCode = ref('')
const startForm = reactive({
  stockCodes: ''
})
const configForm = reactive({
  interval: 300,
  retries: 3
})

const uptime = computed(() => status.value.uptime || 0)
const totalNewsCollected = computed(() => status.value.total_runs * 10)

// ===== 任务配置相关 =====
const tasksLoading = ref(false)
const submittingTask = ref(false)
const taskDialogVisible = ref(false)
const isTaskEdit = ref(false)
const taskFormRef = ref(null)
const tasks = ref([])
const taskStats = ref(null)

const taskForm = reactive({
  id: null,
  name: '',
  task_type: 'stock',
  description: '',
  target_code: '',
  target_name: '',
  collection_interval: 3600,
  retry_times: 3,
  retry_interval: 60
})

const taskRules = {
  name: [
    { required: true, message: '请输入任务名称', trigger: 'blur' },
    { min: 1, max: 100, message: '长度在 1 到 100 个字符', trigger: 'blur' }
  ],
  task_type: [
    { required: true, message: '请选择任务类型', trigger: 'change' }
  ],
  target_code: [
    { required: true, message: '请输入股票代码', trigger: 'blur', validator: (rule, value, callback) => {
      if (taskForm.task_type === 'stock' && !value) {
        callback(new Error('请输入股票代码'))
      } else {
        callback()
      }
    }}
  ],
  target_name: [
    { required: true, message: '请输入板块名称', trigger: 'blur', validator: (rule, value, callback) => {
      if (taskForm.task_type === 'sector' && !value) {
        callback(new Error('请输入板块名称'))
      } else {
        callback()
      }
    }}
  ]
}

// 加载数据
onMounted(() => {
  loadStatus()
  loadTasks()
  // 每 5 秒刷新状态
  setInterval(loadStatus, 5000)
})

// 加载状态
const loadStatus = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector/status`)
    status.value = response.data
    isRunning.value = response.data.is_running
    stockCodes.value = response.data.stock_codes || []
    recentTasks.value = response.data.recent_tasks || []
  } catch (error) {
    console.error('加载状态失败:', error)
  }
}

// 加载任务列表
const loadTasks = async () => {
  tasksLoading.value = true
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/list`)
    tasks.value = response.data
    loadTaskStats()
  } catch (error) {
    console.error('加载任务列表失败:', error)
    ElMessage.error('加载任务列表失败')
  } finally {
    tasksLoading.value = false
  }
}

// 加载任务统计
const loadTaskStats = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/stats/summary`)
    taskStats.value = response.data
  } catch (error) {
    console.error('加载任务统计失败:', error)
  }
}

// 采集控制方法
const handleStart = async () => {
  starting.value = true
  try {
    const codes = startForm.stockCodes
      .split(/[,\n]/)
      .map(s => s.trim())
      .filter(s => s)
    
    await axios.post(`${API_BASE}/api/collector/start`, { stock_codes: codes })
    ElMessage.success('采集服务已启动')
    showStartDialog.value = false
    loadStatus()
  } catch (error) {
    console.error('启动采集失败:', error)
    ElMessage.error('启动采集失败')
  } finally {
    starting.value = false
  }
}

const handleStop = async () => {
  try {
    await axios.post(`${API_BASE}/api/collector/stop`)
    ElMessage.success('采集服务已停止')
    loadStatus()
  } catch (error) {
    console.error('停止采集失败:', error)
    ElMessage.error('停止采集失败')
  }
}

const handleCollectNow = async () => {
  try {
    await axios.post(`${API_BASE}/api/collector/collect-now`)
    ElMessage.success('采集任务已触发')
    loadStatus()
  } catch (error) {
    console.error('立即采集失败:', error)
    ElMessage.error('立即采集失败')
  }
}

const handleAddStock = async () => {
  try {
    await axios.post(`${API_BASE}/api/collector/add-stock`, { code: newStockCode.value })
    ElMessage.success('股票已添加')
    showAddStock.value = false
    newStockCode.value = ''
    loadStatus()
  } catch (error) {
    console.error('添加股票失败:', error)
    ElMessage.error('添加股票失败')
  }
}

const removeStock = async (code) => {
  try {
    await axios.post(`${API_BASE}/api/collector/remove-stock`, { code })
    ElMessage.success('股票已移除')
    loadStatus()
  } catch (error) {
    console.error('移除股票失败:', error)
    ElMessage.error('移除股票失败')
  }
}

const handleSaveConfig = async () => {
  try {
    await axios.post(`${API_BASE}/api/collector/config`, configForm)
    ElMessage.success('配置已保存')
    showConfigDialog.value = false
  } catch (error) {
    console.error('保存配置失败:', error)
    ElMessage.error('保存配置失败')
  }
}

const getTaskType = (status) => {
  const types = {
    PENDING: 'info',
    STARTED: 'warning',
    SUCCESS: 'success',
    FAILURE: 'danger'
  }
  return types[status] || 'info'
}

const getTaskStatusText = (status) => {
  const texts = {
    PENDING: '等待中',
    STARTED: '执行中',
    SUCCESS: '成功',
    FAILURE: '失败'
  }
  return texts[status] || status
}

// 任务配置方法
const showCreateTaskDialog = () => {
  isTaskEdit.value = false
  taskDialogVisible.value = true
}

const editTask = (row) => {
  isTaskEdit.value = true
  taskForm.id = row.id
  taskForm.name = row.name
  taskForm.task_type = row.task_type
  taskForm.description = row.description || ''
  taskForm.target_code = row.target_code || ''
  taskForm.target_name = row.target_name || ''
  taskForm.collection_interval = row.collection_interval
  taskForm.retry_times = row.retry_times
  taskForm.retry_interval = row.retry_interval
  taskDialogVisible.value = true
}

const submitTaskForm = async () => {
  if (!taskFormRef.value) return
  
  await taskFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    submittingTask.value = true
    try {
      const submitData = {
        name: taskForm.name,
        task_type: taskForm.task_type,
        description: taskForm.description,
        target_code: taskForm.target_code,
        target_name: taskForm.target_name,
        collection_interval: taskForm.collection_interval,
        retry_times: taskForm.retry_times,
        retry_interval: taskForm.retry_interval
      }
      
      if (isTaskEdit.value) {
        await axios.put(`${API_BASE}/api/collector-tasks/${taskForm.id}/update`, submitData)
        ElMessage.success('任务已更新')
      } else {
        await axios.post(`${API_BASE}/api/collector-tasks/create`, submitData)
        ElMessage.success('任务已创建')
      }
      
      taskDialogVisible.value = false
      loadTasks()
    } catch (error) {
      console.error('提交任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '提交任务失败')
    } finally {
      submittingTask.value = false
    }
  })
}

const runTask = async (row) => {
  try {
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/run`)
    ElMessage.success('任务已执行')
    loadTasks()
  } catch (error) {
    console.error('执行任务失败:', error)
    ElMessage.error('执行任务失败')
  }
}

const toggleEnable = async (row) => {
  try {
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/toggle-enable`)
    ElMessage.success(row.enabled ? '任务已禁用' : '任务已启用')
    loadTasks()
  } catch (error) {
    console.error('切换任务状态失败:', error)
    ElMessage.error('切换任务状态失败')
  }
}

const deleteTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要删除任务"${row.name}"吗？`, '确认删除', {
      type: 'warning'
    })
    
    await axios.delete(`${API_BASE}/api/collector-tasks/${row.id}/delete`)
    ElMessage.success('任务已删除')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除任务失败:', error)
      ElMessage.error('删除任务失败')
    }
  }
}

const resetTaskForm = () => {
  taskForm.id = null
  taskForm.name = ''
  taskForm.task_type = 'stock'
  taskForm.description = ''
  taskForm.target_code = ''
  taskForm.target_name = ''
  taskForm.collection_interval = 3600
  taskForm.retry_times = 3
  taskForm.retry_interval = 60
  if (taskFormRef.value) {
    taskFormRef.value.clearValidate()
  }
}

const getTypeLabel = (type) => {
  const labels = {
    stock: '个股',
    sector: '板块',
    market: '市场'
  }
  return labels[type] || type
}

const getTypeTag = (type) => {
  const tags = {
    stock: '',
    sector: 'warning',
    market: 'success'
  }
  return tags[type] || ''
}

const formatInterval = (seconds) => {
  if (seconds < 60) return `${seconds}秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}分钟`
  return `${(seconds / 3600).toFixed(1)}小时`
}

const formatDateTime = (datetime) => {
  if (!datetime) return ''
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN')
}

const getSuccessRateColor = (rate) => {
  if (rate >= 90) return '#67C23A'
  if (rate >= 70) return '#E6A23C'
  return '#F56C6C'
}
</script>

<style scoped lang="scss">
.collector-container {
  padding: 20px;
  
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
  }
  
  .control-panel {
    margin: 20px 0;
    
    .el-button {
      margin-right: 10px;
    }
  }
  
  .stock-section {
    margin: 20px 0;
    
    .section-title {
      font-size: 16px;
      font-weight: bold;
      margin-bottom: 10px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    
    .stock-tag {
      margin-right: 10px;
      margin-bottom: 10px;
    }
    
    .add-stock-btn {
      margin-left: 10px;
    }
  }
  
  .task-section {
    margin-top: 20px;
    
    .section-title {
      font-size: 16px;
      font-weight: bold;
      margin-bottom: 10px;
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
      font-size: 14px;
      color: #666;
      margin-top: 5px;
    }
    
    .task-error {
      font-size: 14px;
      color: #F56C6C;
      margin-top: 5px;
    }
  }
  
  .task-configs-section {
    .task-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      
      .section-title {
        font-size: 16px;
        font-weight: bold;
      }
    }
    
    .stats-summary {
      margin-bottom: 20px;
      padding: 15px;
      background: #f5f7fa;
      border-radius: 4px;
      
      .stat-item {
        text-align: center;
        
        .stat-label {
          font-size: 14px;
          color: #909399;
          margin-bottom: 8px;
        }
        
        .stat-value {
          font-size: 24px;
          font-weight: bold;
          color: #303133;
          
          &.running {
            color: #67C23A;
          }
        }
      }
    }
    
    .stats-cell {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 12px;
      color: #666;
    }
    
    .action-buttons {
      display: flex;
      gap: 5px;
    }
  }
}
</style>
