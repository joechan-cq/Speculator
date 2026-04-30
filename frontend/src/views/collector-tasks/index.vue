<template>
  <div class="task-configs-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">任务管理</span>
        </div>
      </template>

      <!-- 标签页 -->
      <el-tabs v-model="activeTab" class="task-tabs">
        <el-tab-pane label="新闻采集任务" name="collector">
          <div class="tab-content">
            <div class="tab-header">
              <div class="tab-title">新闻采集任务</div>
              <el-button type="primary" @click="createTask">
                <el-icon><Plus /></el-icon>
                新建任务
              </el-button>
            </div>
            <!-- 统计摘要 -->
            <div class="stats-summary" v-if="statsSummary">
              <el-row :gutter="20">
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">总任务数</div>
                    <div class="stat-value">{{ statsSummary.total_tasks }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">运行中</div>
                    <div class="stat-value running">{{ statsSummary.running_tasks || 0 }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">等待中</div>
                    <div class="stat-value pending">{{ statsSummary.pending_tasks || 0 }}</div>
                  </div>
                </el-col>
                <el-col :span="6">
                  <div class="stat-item">
                    <div class="stat-label">成功率</div>
                    <div class="stat-value" :style="{ color: getSuccessRateColor(statsSummary.success_rate) }">
                      {{ statsSummary.success_rate }}%
                    </div>
                  </div>
                </el-col>
              </el-row>
            </div>

            <!-- 任务列表 -->
            <el-table :data="tasks" v-loading="loading" style="width: 100%" stripe>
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
                    <el-tag :type="getStatusType(row)" size="small">
                      {{ getStatusLabel(row) }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="统计" width="150">
                  <template #default="{ row }">
                    <div class="stats-cell">
                      <span>运行：{{ row.total_runs }}</span>
                      <span>采集：{{ row.total_collected }}</span>
                    </div>
                  </template>
                </el-table-column>
                <el-table-column label="最后运行" width="180">
                  <template #default="{ row }">
                    {{ row.last_run ? formatDateTime(row.last_run) : '从未' }}
                  </template>
                </el-table-column>
                <el-table-column label="操作" width="400" fixed="right">
                  <template #default="{ row }">
                    <div class="action-buttons">
                      <el-button 
                        size="small" 
                        type="success"
                        @click="runTask(row)"
                        :disabled="!row.enabled"
                      >
                        <el-icon><VideoPlay /></el-icon>
                        执行
                      </el-button>
                      <el-button 
                        size="small" 
                        type="warning"
                        @click="cancelTask(row)"
                        :disabled="!row.is_running"
                      >
                        <el-icon><VideoPause /></el-icon>
                        取消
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

        <el-tab-pane label="情绪分析任务" name="sentiment">
          <div class="tab-content">
            <div class="tab-header">
              <div class="tab-title">情绪分析任务</div>
              <el-button type="primary" @click="createSentimentTask">
                <el-icon><Plus /></el-icon>
                新建任务
              </el-button>
            </div>
            <!-- 情绪分析任务列表 -->
            <el-table :data="sentimentTasks" v-loading="loading" style="width: 100%" stripe>
              <el-table-column prop="name" label="任务名称" min-width="150" />
              <el-table-column prop="description" label="任务描述" min-width="200" show-overflow-tooltip />
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.enabled ? 'success' : 'info'">
                    {{ row.enabled ? '已启用' : '已禁用' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="运行状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.is_running ? 'success' : (row.enabled ? 'warning' : 'info')" size="small">
                    {{ row.is_running ? '运行中' : (row.enabled ? '等待中' : '空闲') }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="时间范围" width="120">
                <template #default="{ row }">
                  {{ row.time_range_hours ? `${row.time_range_hours}小时` : '不限' }}
                </template>
              </el-table-column>
              <el-table-column label="批次大小" width="100">
                <template #default="{ row }">
                  {{ row.batch_size }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="360" fixed="right">
                <template #default="{ row }">
                  <div class="action-buttons">
                    <el-button size="small" type="success" @click="runSentimentTask(row)" :disabled="!row.enabled">
                      <el-icon><VideoPlay /></el-icon>
                      执行
                    </el-button>
                    <el-button 
                      size="small" 
                      type="warning" 
                      @click="cancelSentimentTask(row)" 
                      :disabled="!row.is_running"
                    >
                      <el-icon><VideoPause /></el-icon>
                      取消
                    </el-button>
                    <el-button size="small" @click="editSentimentTask(row)">
                      <el-icon><Edit /></el-icon>
                      编辑
                    </el-button>
                    <el-button 
                      size="small" 
                      :type="row.enabled ? 'warning' : 'success'"
                      @click="toggleSentimentEnable(row)"
                    >
                      {{ row.enabled ? '禁用' : '启用' }}
                    </el-button>
                    <el-button size="small" type="danger" @click="deleteSentimentTask(row)">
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

    <!-- 创建/编辑任务对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑任务' : '新建任务'"
      width="600px"
      @close="resetForm"
    >
      <el-form :model="form" :rules="rules" ref="taskFormRef" label-width="120px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="form.name" placeholder="如：茅台新闻采集" />
        </el-form-item>
        
        <el-form-item label="任务类型" prop="task_type">
          <el-select v-model="form.task_type" placeholder="请选择任务类型" style="width: 100%" :disabled="isEdit" @change="handleTaskTypeChange">
            <el-option label="个股新闻" value="stock" />
            <el-option label="板块新闻" value="sector" />
            <el-option label="市场新闻" value="market" />
          </el-select>
        </el-form-item>

        <el-form-item label="任务描述" prop="description">
          <el-input 
            v-model="form.description" 
            type="textarea" 
            :rows="2"
            placeholder="任务描述（可选）"
          />
        </el-form-item>

        <!-- 个股类型参数 -->
        <el-form-item 
          v-if="form.task_type === 'stock'" 
          label="股票代码" 
          prop="target_code"
        >
          <el-input v-model="form.target_code" placeholder="如：600519" />
        </el-form-item>

        <!-- 板块类型参数 -->
        <el-form-item 
          v-if="form.task_type === 'sector'" 
          label="板块名称" 
          prop="target_name"
        >
          <el-input v-model="form.target_name" placeholder="如：半导体" />
        </el-form-item>

        <el-form-item label="Cron 表达式" prop="cron_expression">
          <el-input v-model="form.cron_expression" placeholder="如：0 */2 * * *（每 2 小时）" @input="handleCronChange">
            <template #append>
              <a href="https://crontab.guru/" target="_blank" class="cron-help-link">
                <el-icon><QuestionFilled /></el-icon>
              </a>
            </template>
          </el-input>
          <div class="form-tip">定时执行表达式，留空表示手动执行 | <a href="https://crontab.guru/" target="_blank" class="form-tip-link">Cron 表达式生成器</a></div>
          <div v-if="parsedInterval" class="form-tip" style="color: #67C23A; margin-top: 5px;">
            采集间隔：{{ formatInterval(parsedInterval) }}
          </div>
        </el-form-item>

        <el-form-item label="重试次数" prop="retry_times">
          <el-input-number v-model="form.retry_times" :min="0" :max="10" style="width: 100%" />
        </el-form-item>

        <el-form-item label="重试间隔（秒）" prop="retry_interval">
          <el-input-number v-model="form.retry_interval" :min="10" :step="10" style="width: 100%" />
        </el-form-item>

        <el-form-item label="数据源" prop="data_sources">
          <el-select 
            v-model="form.data_sources" 
            multiple 
            placeholder="请选择数据源" 
            style="width: 100%"
          >
            <template v-if="form.task_type === 'market'">
              <el-option label="财新网" value="caixin" />
              <el-option label="东方财富（全部）" value="eastmoney_all" />
              <el-option label="百度经济" value="baidu_economic" />
              <el-option label="CCTV 新闻" value="cctv" />
              <el-option label="期货新闻" value="futures" />
            </template>
            <template v-else>
              <el-option label="东方财富" value="eastmoney" />
              <el-option label="新浪财经" value="sina" />
              <el-option label="同花顺" value="ths" />
            </template>
          </el-select>
          <div class="form-tip">可多选，按选择顺序依次采集</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">
          {{ isEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 情绪分析任务对话框 -->
    <el-dialog
      v-model="sentimentDialogVisible"
      :title="isSentimentEdit ? '编辑情绪分析任务' : '新建情绪分析任务'"
      width="600px"
      @close="resetSentimentForm"
    >
      <el-form :model="sentimentForm" :rules="sentimentRules" ref="sentimentFormRef" label-width="120px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="sentimentForm.name" placeholder="如：新闻情绪分析" />
        </el-form-item>
        
        <el-form-item label="任务描述" prop="description">
          <el-input 
            v-model="sentimentForm.description" 
            type="textarea" 
            :rows="2"
            placeholder="任务描述（可选）"
          />
        </el-form-item>

        <el-form-item label="时间范围" prop="time_range_hours">
          <el-input-number v-model="sentimentForm.time_range_hours" :min="0" :max="720" :step="1" style="width: 100%" />
          <div class="form-tip">分析最近 N 小时内的新闻（0 表示不限）</div>
        </el-form-item>

        <el-form-item label="批次大小" prop="batch_size">
          <el-input-number v-model="sentimentForm.batch_size" :min="1" :max="100" :step="1" style="width: 100%" />
          <div class="form-tip">每批处理的新闻数量</div>
        </el-form-item>

        <el-form-item label="Cron 表达式" prop="cron_expression">
          <el-input v-model="sentimentForm.cron_expression" placeholder="如：0 */2 * * *（每 2 小时）" />
          <div class="form-tip">定时执行表达式，留空表示手动执行</div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="sentimentDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitSentimentForm" :loading="submitting">
          {{ isSentimentEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Edit, Delete, VideoPlay, VideoPause, Timer, Document, DataLine, Warning, QuestionFilled } from '@element-plus/icons-vue'
import axios from 'axios'
import wsService from '@/services/websocket'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// WebSocket 取消订阅函数
let wsUnsubscribe = null

// 状态
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const taskFormRef = ref(null)

// 服务状态（仅用于显示）
const serviceStatus = ref(null)

// 标签页
const activeTab = ref('collector')

// 任务列表
const tasks = ref([])

// 情绪分析任务列表
const sentimentTasks = ref([])

// 统计摘要
const statsSummary = ref(null)

// 情绪分析任务对话框
const sentimentDialogVisible = ref(false)
const isSentimentEdit = ref(false)
const sentimentFormRef = ref(null)

// 情绪分析任务表单
const sentimentForm = reactive({
  id: null,
  name: '',
  description: '',
  time_range_hours: 24,
  batch_size: 20,
  cron_expression: ''
})

// 情绪分析任务表单验证规则
const sentimentRules = {
  name: [
    { required: true, message: '请输入任务名称', trigger: 'blur' }
  ]
}

// 表单数据
const form = reactive({
  name: '',
  task_type: 'stock',
  description: '',
  target_code: '',
  target_name: '',
  collection_interval: 3600,
  cron_expression: '',
  retry_times: 3,
  retry_interval: 60,
  data_sources: ['eastmoney']
})

// 任务类型切换时重置数据源
const handleTaskTypeChange = (type) => {
  if (type === 'market') {
    form.data_sources = ['eastmoney_all']
  } else {
    form.data_sources = ['eastmoney']
  }
}

// 表单验证规则
const rules = {
  name: [
    { required: true, message: '请输入任务名称', trigger: 'blur' },
    { min: 1, max: 100, message: '长度在 1 到 100 个字符', trigger: 'blur' }
  ],
  task_type: [
    { required: true, message: '请选择任务类型', trigger: 'change' }
  ],
  target_code: [
    { required: true, message: '请输入股票代码', trigger: 'blur', validator: (rule, value, callback) => {
      if (form.task_type === 'stock' && !value) {
        callback(new Error('请输入股票代码'))
      } else {
        callback()
      }
    }}
  ],
  target_name: [
    { required: true, message: '请输入板块名称', trigger: 'blur', validator: (rule, value, callback) => {
      if (form.task_type === 'sector' && !value) {
        callback(new Error('请输入板块名称'))
      } else {
        callback()
      }
    }}
  ]
}

// 计算当前编辑的任务 ID
const currentTaskId = computed(() => form.id)

// 计算解析后的采集间隔
const parsedInterval = computed(() => {
  if (!form.cron_expression) return null
  return parseCronInterval(form.cron_expression)
})

// 处理 Cron 表达式变化
const handleCronChange = () => {
  const interval = parseCronInterval(form.cron_expression)
  if (interval) {
    form.collection_interval = interval
  }
}

// 加载任务列表
const loadTasks = async () => {
  loading.value = true
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/list`)
    tasks.value = response.data
    loadStatsSummary()
  } catch (error) {
    console.error('加载任务列表失败:', error)
    ElMessage.error('加载任务列表失败')
  } finally {
    loading.value = false
  }
}

// 加载统计摘要
const loadStatsSummary = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/stats/summary`)
    statsSummary.value = response.data
  } catch (error) {
    console.error('加载统计摘要失败:', error)
  }
}

// 加载服务状态（仅用于显示）
const loadServiceStatus = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector/status`)
    serviceStatus.value = response.data
  } catch (error) {
    console.error('加载服务状态失败:', error)
  }
}

// 显示创建对话框
const showCreateDialog = () => {
  isEdit.value = false
  dialogVisible.value = true
}

// 新建任务
const createTask = () => {
  showCreateDialog()
}

// 编辑任务
const editTask = (row) => {
  isEdit.value = true
  form.id = row.id
  form.name = row.name
  form.task_type = row.task_type
  form.description = row.description || ''
  form.target_code = row.target_code || ''
  form.target_name = row.target_name || ''
  form.collection_interval = row.collection_interval
  form.cron_expression = row.cron_expression || ''
  form.retry_times = row.retry_times
  form.retry_interval = row.retry_interval
  
  // 根据 Cron 表达式自动计算采集间隔
  const cronInterval = parseCronInterval(form.cron_expression)
  if (cronInterval) {
    form.collection_interval = cronInterval
  }
  
  // 处理数据源默认值
  if (row.data_sources && row.data_sources.length > 0) {
    form.data_sources = row.data_sources
  } else {
    // 根据任务类型设置默认数据源
    if (row.task_type === 'market') {
      form.data_sources = ['eastmoney_all']
    } else {
      form.data_sources = ['eastmoney']
    }
  }
  
  dialogVisible.value = true
}

// ========== 情绪分析任务相关方法 ==========

// 加载情绪分析任务列表
const loadSentimentTasks = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/sentiment-tasks/configs`, {
      params: { page: 1, page_size: 100 }
    })
    if (response.data.success) {
      sentimentTasks.value = response.data.data
    }
  } catch (error) {
    console.error('加载情绪分析任务失败:', error)
  }
}

// 新建情绪分析任务
const createSentimentTask = () => {
  isSentimentEdit.value = false
  resetSentimentForm()
  sentimentDialogVisible.value = true
}

// 编辑情绪分析任务
const editSentimentTask = (row) => {
  isSentimentEdit.value = true
  sentimentForm.id = row.id
  sentimentForm.name = row.name
  sentimentForm.description = row.description || ''
  sentimentForm.time_range_hours = row.time_range_hours || 24
  sentimentForm.batch_size = row.batch_size || 20
  sentimentForm.cron_expression = row.cron_expression || ''
  sentimentDialogVisible.value = true
}

// 删除情绪分析任务
const deleteSentimentTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要删除情绪分析任务"${row.name}"吗？`, '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await axios.delete(`${API_BASE}/api/sentiment-tasks/configs/${row.id}`)
    ElMessage.success('删除成功')
    loadSentimentTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

// 执行情绪分析任务
const runSentimentTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要立即执行情绪分析任务"${row.name}"吗？`, '确认执行', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/execute/${row.id}`)
    
    if (response.data.success) {
      ElMessage.success('任务已启动，请在任务队列中查看执行状态')
      loadSentimentTasks()
    } else {
      ElMessage.warning(response.data.message || '任务执行失败')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('执行任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '执行任务失败')
    }
  }
}

// 取消情绪分析任务
const cancelSentimentTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要取消情绪分析任务"${row.name}"吗？`, '确认取消', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/cancel/${row.id}`)
    
    if (response.data.success) {
      ElMessage.success('任务已取消')
      loadSentimentTasks()
    } else {
      ElMessage.warning(response.data.message || '取消任务失败')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('取消任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '取消任务失败')
    }
  }
}

// 切换情绪分析任务启用/禁用
const toggleSentimentEnable = async (row) => {
  const action = row.enabled ? '禁用' : '启用'
  try {
    await ElMessageBox.confirm(`确定要${action}情绪分析任务"${row.name}"吗？`, `确认${action}`, {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    const endpoint = row.enabled ? 'disable' : 'enable'
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/configs/${row.id}/${endpoint}`)
    
    if (response.data.success) {
      ElMessage.success(`任务已${action}`)
      loadSentimentTasks()
    } else {
      ElMessage.warning(response.data.message || `${action}任务失败`)
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error(`${action}任务失败:`, error)
      ElMessage.error(error.response?.data?.detail || `${action}任务失败`)
    }
  }
}

// 重置情绪分析表单
const resetSentimentForm = () => {
  Object.assign(sentimentForm, {
    id: null,
    name: '',
    description: '',
    time_range_hours: 24,
    batch_size: 20,
    cron_expression: ''
  })
  if (sentimentFormRef.value) {
    sentimentFormRef.value.clearValidate()
  }
}

// 提交情绪分析表单
const submitSentimentForm = async () => {
  if (!sentimentFormRef.value) return
  
  await sentimentFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    try {
      submitting.value = true
      
      const data = {
        name: sentimentForm.name,
        description: sentimentForm.description,
        time_range_hours: sentimentForm.time_range_hours,
        batch_size: sentimentForm.batch_size,
        cron_expression: sentimentForm.cron_expression || null,
        task_type: 'manual',
        enabled: true
      }
      
      if (isSentimentEdit.value) {
        await axios.put(`${API_BASE}/api/sentiment-tasks/configs/${sentimentForm.id}`, data)
        ElMessage.success('保存成功')
      } else {
        await axios.post(`${API_BASE}/api/sentiment-tasks/configs`, data)
        ElMessage.success('创建成功')
      }
      
      sentimentDialogVisible.value = false
      loadSentimentTasks()
    } catch (error) {
      console.error('提交失败:', error)
      ElMessage.error(error.response?.data?.detail || '提交失败')
    } finally {
      submitting.value = false
    }
  })
}

// 提交表单
const submitForm = async () => {
  if (!taskFormRef.value) return
  
  await taskFormRef.value.validate(async (valid) => {
    if (!valid) return
    
    submitting.value = true
    try {
      const submitData = {
        name: form.name,
        task_type: form.task_type,
        description: form.description,
        target_code: form.target_code,
        target_name: form.target_name,
        collection_interval: form.collection_interval,
        cron_expression: form.cron_expression || null,
        retry_times: form.retry_times,
        retry_interval: form.retry_interval,
        data_sources: form.data_sources
      }
      
      if (isEdit.value) {
        // 更新
        await axios.put(`${API_BASE}/api/collector-tasks/${form.id}/update`, submitData)
        ElMessage.success('任务已更新')
      } else {
        // 创建
        await axios.post(`${API_BASE}/api/collector-tasks/create`, submitData)
        ElMessage.success('任务已创建')
      }
      
      dialogVisible.value = false
      loadTasks()
    } catch (error) {
      console.error('提交任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '提交任务失败')
    } finally {
      submitting.value = false
    }
  })
}

// 重置表单
const resetForm = () => {
  if (taskFormRef.value) {
    taskFormRef.value.resetFields()
  }
  form.id = null
  form.name = ''
  form.task_type = 'stock'
  form.description = ''
  form.target_code = ''
  form.target_name = ''
  form.collection_interval = 3600
  form.retry_times = 3
  form.retry_interval = 60
  form.data_sources = ['eastmoney']
}

// 执行任务
const runTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要立即执行任务"${row.name}"吗？`, '确认执行', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/run`)
    ElMessage.success('任务已提交执行')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('执行任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '执行任务失败')
    }
  }
}

// 取消任务
const cancelTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要取消任务"${row.name}"吗？`, '确认取消', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/cancel`)
    ElMessage.success('任务已取消')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('取消任务失败:', error)
      ElMessage.error(error.response?.data?.detail || '取消任务失败')
    }
  }
}

// 切换启用状态
const toggleEnable = async (row) => {
  try {
    if (row.enabled) {
      await ElMessageBox.confirm(`确定要禁用任务"${row.name}"吗？`, '确认禁用', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      })
    }
    
    const url = row.enabled 
      ? `${API_BASE}/api/collector-tasks/${row.id}/disable`
      : `${API_BASE}/api/collector-tasks/${row.id}/enable`
    
    await axios.post(url)
    ElMessage.success(row.enabled ? '任务已禁用' : '任务已启用')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('操作失败:', error)
      ElMessage.error(error.response?.data?.detail || '操作失败')
    }
  }
}

// 删除任务
const deleteTask = async (row) => {
  try {
    await ElMessageBox.confirm(`确定要删除任务"${row.name}"吗？`, '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'error'
    })
    
    await axios.delete(`${API_BASE}/api/collector-tasks/${row.id}/delete`)
    ElMessage.success('任务已删除')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

// 工具函数
const getTypeLabel = (type) => {
  const labels = {
    stock: '个股',
    sector: '板块',
    market: '市场'
  }
  return labels[type] || type
}

const getTypeTag = (type) => {
  const types = {
    stock: '',
    sector: 'success',
    market: 'warning'
  }
  return types[type] || 'info'
}

const formatInterval = (seconds) => {
  if (seconds >= 3600) {
    return `${(seconds / 3600).toFixed(1)}小时`
  } else if (seconds >= 60) {
    return `${(seconds / 60).toFixed(0)}分钟`
  }
  return `${seconds}秒`
}

// 从 Cron 表达式解析采集间隔（秒）
const parseCronInterval = (cronExpression) => {
  if (!cronExpression) return null
  
  const parts = cronExpression.trim().split(/\s+/)
  if (parts.length < 5) return null
  
  const [minute, hour, dayOfMonth, month, dayOfWeek] = parts
  
  // 解析小时部分：*/3 表示每 3 小时
  if (hour.startsWith('*/')) {
    const hours = parseInt(hour.substring(2))
    if (!isNaN(hours) && hours > 0) {
      return hours * 3600
    }
  }
  
  // 解析分钟部分：*/30 表示每 30 分钟
  if (minute.startsWith('*/')) {
    const minutes = parseInt(minute.substring(2))
    if (!isNaN(minutes) && minutes > 0) {
      return minutes * 60
    }
  }
  
  // 固定时间点：如 0 9 * * * 表示每天 9 点（24 小时间隔）
  if (hour !== '*' && minute !== '*' && dayOfMonth === '*' && month === '*') {
    if (dayOfWeek === '*') {
      return 24 * 3600 // 每天
    }
  }
  
  return null
}

// 获取任务状态类型
const getStatusType = (row) => {
  if (!row.enabled) {
    return 'info' // 任务已禁用
  }
  if (row.is_running) {
    return 'success' // 运行中
  }
  return 'warning' // 等待中（已启用但未运行）
}

// 获取任务状态标签
const getStatusLabel = (row) => {
  if (!row.enabled) {
    return '已禁用' // 任务已禁用
  }
  if (row.is_running) {
    return '运行中' // 正在执行
  }
  return '等待中' // 已启用，等待下次执行
}

const formatDateTime = (isoString) => {
  if (!isoString) return '从未'
  const date = new Date(isoString)
  return date.toLocaleString('zh-CN')
}

const getSuccessRateColor = (rate) => {
  if (rate >= 90) return '#67C23A'
  if (rate >= 70) return '#E6A23C'
  return '#F56C6C'
}

// 生命周期
onMounted(() => {
  // 初始化 WebSocket 连接
  initWebSocket()
  
  loadTasks()
  loadServiceStatus()
  loadSentimentTasks()
})

onUnmounted(() => {
  // 清理 WebSocket 连接
  if (wsUnsubscribe) {
    wsUnsubscribe()
  }
  wsService.disconnect()
})

/**
 * 初始化 WebSocket 连接
 */
const initWebSocket = () => {
  // 连接 WebSocket 服务器
  wsService.connect(API_BASE, 'collector-tasks-page')
  
  // 订阅任务频道
  wsUnsubscribe = wsService.subscribe('tasks', handleTaskEvent)
}

/**
 * 处理任务事件
 * @param {Object} event - 事件对象
 */
const handleTaskEvent = (event) => {
  console.log('任务管理页面收到任务事件:', event)
  
  const { eventType, data } = event
  
  // 任务配置或状态变化，刷新任务列表
  if (['task_updated', 'task_status_changed'].includes(eventType)) {
    console.log(`任务 ${data.task_name} 发生变化，刷新列表`)
    loadTasks()
    loadServiceStatus()
    loadSentimentTasks()
  }
}
</script>

<style scoped lang="scss">
.task-configs-container {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  
  .title {
    font-size: 18px;
    font-weight: bold;
  }
  
  .header-actions {
    display: flex;
    align-items: center;
  }
}

.service-monitor {
  margin-bottom: 20px;
  padding: 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  color: white;
  
  &.stopped {
    background: #fdf6ec;
    border: 1px solid #faecd8;
    
    .stop-hint {
      background: transparent;
      border: none;
      color: #e6a23c;
      
      :deep(.el-alert__title) {
        font-size: 16px;
        font-weight: bold;
      }
    }
  }
  
  .status-cards {
    margin-bottom: 16px;
    
    :deep(.el-statistic) {
      --el-statistic-content-color: white;
      --el-statistic-title-color: rgba(255, 255, 255, 0.8);
    }
  }
  
  .control-buttons {
    text-align: right;
  }
}

.stats-summary {
  margin-bottom: 20px;
  padding: 15px;
  background: #f5f7fa;
  border-radius: 4px;
}

.task-tabs {
  margin-top: 20px;
  
  .tab-content {
    position: relative;
    min-height: 400px;
    
    .tab-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      
      .tab-title {
        font-size: 16px;
        font-weight: bold;
      }
    }
    
    .table-disabled {
      position: relative;
    }
    
    .service-stop-overlay {
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      z-index: 10;
      
      .overlay-alert {
        margin-bottom: 16px;
      }
    }
  }
}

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
      color: #67C23A;  // 运行中 - 绿色
    }
    
    &.pending {
      color: #E6A23C;  // 等待中 - 橙色
    }
    
    &.enabled {
      color: #409EFF;  // 已启用 - 蓝色
    }
  }
}

.stats-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: #606266;
}

.action-buttons {
  display: flex;
  gap: 4px;
  flex-wrap: nowrap;
  
  .el-button {
    flex-shrink: 0;
    padding: 4px 8px;
    font-size: 12px;
  }
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.form-tip-link {
  color: #409eff;
  text-decoration: none;
  
  &:hover {
    text-decoration: underline;
  }
}

.cron-help-link {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #409eff;
  text-decoration: none;
  cursor: pointer;
  
  &:hover {
    color: #66b1ff;
  }
}
</style>
