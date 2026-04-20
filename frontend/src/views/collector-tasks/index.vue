<template>
  <div class="task-configs-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">采集任务管理</span>
          <el-button type="primary" @click="showCreateDialog">
            <el-icon><Plus /></el-icon>
            新建任务
          </el-button>
        </div>
      </template>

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
              <div class="stat-value running">{{ statsSummary.running_tasks }}</div>
            </div>
          </el-col>
          <el-col :span="6">
            <div class="stat-item">
              <div class="stat-label">采集新闻数</div>
              <div class="stat-value">{{ statsSummary.total_news }}</div>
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
          <el-select v-model="form.task_type" placeholder="请选择任务类型" style="width: 100%" :disabled="isEdit">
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

        <el-form-item label="采集间隔（秒）" prop="collection_interval">
          <el-input-number v-model="form.collection_interval" :min="60" :step="60" style="width: 100%" />
        </el-form-item>

        <el-form-item label="重试次数" prop="retry_times">
          <el-input-number v-model="form.retry_times" :min="0" :max="10" style="width: 100%" />
        </el-form-item>

        <el-form-item label="重试间隔（秒）" prop="retry_interval">
          <el-input-number v-model="form.retry_interval" :min="10" :step="10" style="width: 100%" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">
          {{ isEdit ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Edit, Delete, VideoPlay } from '@element-plus/icons-vue'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// 状态
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const taskFormRef = ref(null)

// 任务列表
const tasks = ref([])

// 统计摘要
const statsSummary = ref(null)

// 表单数据
const form = reactive({
  name: '',
  task_type: 'stock',
  description: '',
  target_code: '',
  target_name: '',
  collection_interval: 3600,
  retry_times: 3,
  retry_interval: 60
})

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

// 显示创建对话框
const showCreateDialog = () => {
  isEdit.value = false
  dialogVisible.value = true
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
  form.retry_times = row.retry_times
  form.retry_interval = row.retry_interval
  dialogVisible.value = true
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
        retry_times: form.retry_times,
        retry_interval: form.retry_interval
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
  loadTasks()
})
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
  color: #606266;
}

.action-buttons {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}
</style>
