<template>
  <div class="data-viewer-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">数据查看</span>
          <div class="header-actions">
            <el-button type="primary" size="small" @click="goToTaskManagement">
              <el-icon><DataAnalysis /></el-icon>
              任务管理
            </el-button>
            <el-button @click="refreshData" :loading="loading" circle>
              <el-icon><Refresh /></el-icon>
            </el-button>
          </div>
        </div>
      </template>

      <!-- 表切换标签 -->
      <el-tabs v-model="currentTable" @tab-change="loadData">
        <el-tab-pane
          v-for="table in tables"
          :key="table.name"
          :label="table.label"
          :name="table.name"
        >
          <el-tooltip :content="table.description" placement="top">
            <el-icon class="table-info-icon"><InfoFilled /></el-icon>
          </el-tooltip>
        </el-tab-pane>
      </el-tabs>

      <!-- 筛选条件 -->
      <div class="filter-bar" v-if="currentTable === 'news' || currentTable === 'collection-log' || currentTable === 'task-configs'">
        <el-form :inline="true" :model="filters" size="small">
          <template v-if="currentTable === 'news'">
            <el-form-item label="新闻类型">
              <el-select v-model="filters.news_type" placeholder="全部" clearable style="width: 120px;">
                <el-option label="个股" value="stock" />
                <el-option label="板块" value="sector" />
                <el-option label="市场" value="market" />
              </el-select>
            </el-form-item>
            <el-form-item label="目标代码">
              <el-input v-model="filters.target_code" placeholder="股票代码" clearable style="width: 150px;" />
            </el-form-item>
            <el-form-item label="关键词">
              <el-input v-model="filters.keyword" placeholder="标题/内容关键词" clearable style="width: 200px;" />
            </el-form-item>
          </template>

          <template v-if="currentTable === 'collection-log'">
            <el-form-item label="状态">
              <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px;">
                <el-option label="成功" value="success" />
                <el-option label="失败" value="failed" />
                <el-option label="部分成功" value="partial" />
              </el-select>
            </el-form-item>
            <el-form-item label="数据源">
              <el-input v-model="filters.source" placeholder="数据源名称" clearable style="width: 150px;" />
            </el-form-item>
          </template>

          <template v-if="currentTable === 'task-configs'">
            <el-form-item label="状态">
              <el-select v-model="filters.enabled" placeholder="全部" clearable style="width: 120px;">
                <el-option label="启用" :value="true" />
                <el-option label="禁用" :value="false" />
              </el-select>
            </el-form-item>
            <el-form-item label="任务类型">
              <el-select v-model="filters.task_type" placeholder="全部" clearable style="width: 120px;">
                <el-option label="个股" value="stock" />
                <el-option label="板块" value="sector" />
                <el-option label="市场" value="market" />
              </el-select>
            </el-form-item>
          </template>

          <el-form-item>
            <el-button type="primary" @click="handleFilter">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <!-- 数据表格 -->
      <el-table
        :data="tableData"
        v-loading="loading"
        stripe
        style="width: 100%"
        :max-height="600"
      >
        <!-- 新闻数据表格 -->
        <template v-if="currentTable === 'news'">
          <el-table-column type="expand">
            <template #default="props">
              <div class="news-detail">
                <el-descriptions title="详细信息" :columns="2" border>
                  <el-descriptions-item label="ID">{{ props.row.id }}</el-descriptions-item>
                  <el-descriptions-item label="标题">{{ props.row.title }}</el-descriptions-item>
                  <el-descriptions-item label="内容" :span="2">
                    <div class="content-text">{{ props.row.content || '无' }}</div>
                  </el-descriptions-item>
                  <el-descriptions-item label="来源">{{ props.row.source || '无' }}</el-descriptions-item>
                  <el-descriptions-item label="URL" :span="2">
                    <el-link :href="props.row.url" target="_blank" type="primary" v-if="props.row.url">
                      {{ props.row.url }}
                    </el-link>
                    <span v-else>无</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="发布时间">{{ formatDateTime(props.row.publish_time) }}</el-descriptions-item>
                  <el-descriptions-item label="入库时间">{{ formatDateTime(props.row.created_at) }}</el-descriptions-item>
                  <el-descriptions-item label="更新时间">{{ formatDateTime(props.row.updated_at) }}</el-descriptions-item>
                  <el-descriptions-item label="新闻类型">
                    <el-tag size="small" :type="getNewsTypeTag(props.row.news_type)">
                      {{ getNewsTypeText(props.row.news_type) }}
                    </el-tag>
                  </el-descriptions-item>
                  <el-descriptions-item label="目标代码">{{ props.row.target_code || '无' }}</el-descriptions-item>
                  <el-descriptions-item label="目标名称">{{ props.row.target_name || '无' }}</el-descriptions-item>
                  <el-descriptions-item label="关键词" :span="2">
                    <el-tag
                      v-for="(keyword, index) in parseKeywords(props.row.keywords)"
                      :key="index"
                      size="small"
                      style="margin-right: 5px;"
                    >
                      {{ keyword }}
                    </el-tag>
                    <span v-if="!props.row.keywords">无</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="情感标签">
                    <el-tag
                      size="small"
                      :type="props.row.sentiment_label === '正面' ? 'success' : props.row.sentiment_label === '负面' ? 'danger' : 'info'"
                      v-if="props.row.sentiment_label"
                    >
                      {{ props.row.sentiment_label }}
                    </el-tag>
                    <span v-else>无</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="情感得分">
                    <span :style="{ color: getSentimentColor(props.row.sentiment_score) }">
                      {{ props.row.sentiment_score !== null ? props.row.sentiment_score.toFixed(2) : '无' }}
                    </span>
                  </el-descriptions-item>
                  <el-descriptions-item label="重要性评分">
                    <div v-if="props.row.importance_score" style="display: flex; align-items: center; gap: 10px;">
                      <el-progress 
                        :percentage="props.row.importance_score * 100" 
                        :stroke-width="10"
                        :show-text="false"
                        style="flex: 1; max-width: 150px;"
                      />
                      <span style="font-weight: bold; color: #ff9900; min-width: 40px;">
                        {{ props.row.importance_score.toFixed(2) }}
                      </span>
                    </div>
                    <span v-else style="color: #999;">无</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="摘要" :span="2">
                    {{ props.row.summary || '无' }}
                  </el-descriptions-item>
                  <el-descriptions-item label="标签" :span="2">
                    <el-tag
                      v-for="(tag, index) in parseTags(props.row.tags)"
                      :key="index"
                      size="small"
                      style="margin-right: 5px;"
                    >
                      {{ tag }}
                    </el-tag>
                    <span v-if="!props.row.tags">无</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="原始数据" :span="2">
                    <pre class="raw-data">{{ props.row.raw_data ? JSON.stringify(JSON.parse(props.row.raw_data), null, 2) : '无' }}</pre>
                  </el-descriptions-item>
                  <el-descriptions-item label="数据指纹" :span="2">
                    <code>{{ props.row.checksum || '无' }}</code>
                  </el-descriptions-item>
                </el-descriptions>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="title" label="标题" min-width="300" show-overflow-tooltip />
          <el-table-column prop="source" label="来源" width="100" />
          <el-table-column prop="news_type" label="类型" width="80">
            <template #default="scope">
              <el-tag size="small" :type="getNewsTypeTag(scope.row.news_type)">
                {{ getNewsTypeText(scope.row.news_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="target_code" label="代码" width="100" />
          <el-table-column prop="target_name" label="名称" width="120" show-overflow-tooltip />
          <el-table-column prop="publish_time" label="发布时间" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.publish_time) }}
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="入库时间" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.created_at) }}
            </template>
          </el-table-column>
        </template>

        <!-- 采集日志表格 -->
        <template v-if="currentTable === 'collection-log'">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="source" label="数据源" width="100" />
          <el-table-column prop="news_type" label="类型" width="80">
            <template #default="scope">
              <el-tag size="small" :type="getNewsTypeTag(scope.row.news_type)">
                {{ getNewsTypeText(scope.row.news_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="target_code" label="目标代码" width="100" />
          <el-table-column prop="total_count" label="总数" width="70" />
          <el-table-column prop="new_count" label="新增" width="70">
            <template #default="scope">
              <el-tag size="small" type="success">{{ scope.row.new_count }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="duplicate_count" label="去重" width="70" />
          <el-table-column prop="error_count" label="错误" width="70">
            <template #default="scope">
              <el-tag size="small" type="danger" v-if="scope.row.error_count > 0">
                {{ scope.row.error_count }}
              </el-tag>
              <span v-else>0</span>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="80">
            <template #default="scope">
              <el-tag size="small" :type="getStatusTag(scope.row.status)">
                {{ getStatusText(scope.row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="采集时间" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column prop="error_message" label="错误信息" min-width="200" show-overflow-tooltip />
        </template>

        <!-- 任务配置表格 -->
        <template v-if="currentTable === 'task-configs'">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="name" label="任务名称" min-width="150" />
          <el-table-column prop="task_type" label="类型" width="80">
            <template #default="scope">
              <el-tag size="small" :type="getNewsTypeTag(scope.row.task_type)">
                {{ getNewsTypeText(scope.row.task_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="target_code" label="目标代码" width="100" />
          <el-table-column prop="collection_interval" label="采集间隔" width="90">
            <template #default="scope">
              {{ formatInterval(scope.row.collection_interval) }}
            </template>
          </el-table-column>
          <el-table-column prop="cron_expression" label="Cron 表达式" width="150">
            <template #default="scope">
              <span v-if="scope.row.cron_expression">{{ scope.row.cron_expression }}</span>
              <span v-else>手动执行</span>
            </template>
          </el-table-column>
          <el-table-column prop="enabled" label="状态" width="70">
            <template #default="scope">
              <el-tag size="small" :type="scope.row.enabled ? 'success' : 'info'">
                {{ scope.row.enabled ? '启用' : '禁用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="total_runs" label="运行次数" width="80" />
          <el-table-column prop="success_runs" label="成功" width="70">
            <template #default="scope">
              <el-tag size="small" type="success">{{ scope.row.success_runs }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="failed_runs" label="失败" width="70">
            <template #default="scope">
              <el-tag size="small" type="danger">{{ scope.row.failed_runs }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="next_run" label="下次执行" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.next_run) }}
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.created_at) }}
            </template>
          </el-table-column>
        </template>

        <!-- 系统配置表格 -->
        <template v-if="currentTable === 'config'">
          <el-table-column prop="key" label="配置键" width="200" />
          <el-table-column prop="value" label="配置值" min-width="200" />
          <el-table-column prop="description" label="描述" min-width="250" show-overflow-tooltip />
          <el-table-column prop="updated_at" label="更新时间" width="160">
            <template #default="scope">
              {{ formatDateTime(scope.row.updated_at) }}
            </template>
          </el-table-column>
        </template>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadData"
          @current-change="loadData"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, InfoFilled, DataAnalysis } from '@element-plus/icons-vue'
import axios from 'axios'

const router = useRouter()

// 当前表
const currentTable = ref('news')

// 表列表
const tables = ref([])

// 加载状态
const loading = ref(false)

// 表格数据
const tableData = ref([])

// 分页
const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

// 筛选条件
const filters = reactive({
  news_type: '',
  target_code: '',
  keyword: '',
  status: '',
  source: '',
  enabled: null,
  task_type: ''
})

// 加载表列表
const loadTables = async () => {
  try {
    const res = await axios.get('/api/data/tables')
    tables.value = res.data.tables
  } catch (error) {
    ElMessage.error('加载表列表失败：' + error.message)
  }
}

// 加载数据
const loadData = async () => {
  loading.value = true
  try {
    let url = `/api/data/${currentTable.value}`
    const params = {
      page: pagination.page,
      page_size: pagination.page_size
    }

    // 添加筛选条件
    if (currentTable.value === 'news') {
      if (filters.news_type) params.news_type = filters.news_type
      if (filters.target_code) params.target_code = filters.target_code
      if (filters.keyword) params.keyword = filters.keyword
    } else if (currentTable.value === 'collection-log') {
      if (filters.status) params.status = filters.status
      if (filters.source) params.source = filters.source
    } else if (currentTable.value === 'task-configs') {
      if (filters.enabled !== null && filters.enabled !== '') params.enabled = filters.enabled
      if (filters.task_type) params.task_type = filters.task_type
    }

    const res = await axios.get(url, { params })
    tableData.value = res.data.data
    pagination.total = res.data.total
  } catch (error) {
    ElMessage.error('加载数据失败：' + error.message)
  } finally {
    loading.value = false
  }
}

// 刷新数据
const refreshData = () => {
  loadData()
}

// 处理筛选
const handleFilter = () => {
  pagination.page = 1
  loadData()
}

// 重置筛选
const resetFilters = () => {
  Object.keys(filters).forEach(key => {
    filters[key] = key === 'enabled' ? null : ''
  })
  pagination.page = 1
  loadData()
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

// 格式化间隔
const formatInterval = (seconds) => {
  if (!seconds && seconds !== 0) return '-'
  if (seconds < 60) return `${seconds}秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}分钟`
  return `${(seconds / 3600).toFixed(1)}小时`
}

// 获取新闻类型标签
const getNewsTypeTag = (type) => {
  const tags = {
    stock: 'info',
    sector: 'warning',
    market: 'success'
  }
  return tags[type] || 'info'
}

// 获取新闻类型文本
const getNewsTypeText = (type) => {
  const texts = {
    stock: '个股',
    sector: '板块',
    market: '市场'
  }
  return texts[type] || type
}

// 获取状态标签
const getStatusTag = (status) => {
  const tags = {
    success: 'success',
    failed: 'danger',
    partial: 'warning'
  }
  return tags[status] || 'info'
}

// 获取状态文本
const getStatusText = (status) => {
  const texts = {
    success: '成功',
    failed: '失败',
    partial: '部分成功'
  }
  return texts[status] || status
}

// 解析关键词
const parseKeywords = (keywordsStr) => {
  if (!keywordsStr) return []
  try {
    // 如果是字符串，尝试解析 JSON
    if (typeof keywordsStr === 'string') {
      return JSON.parse(keywordsStr)
    }
    return keywordsStr
  } catch (e) {
    // 如果不是 JSON，直接返回原字符串分割
    return keywordsStr.split(',')
  }
}

// 解析标签
const parseTags = (tagsStr) => {
  if (!tagsStr) return []
  try {
    // 如果是字符串，尝试解析 JSON
    if (typeof tagsStr === 'string') {
      return JSON.parse(tagsStr)
    }
    return tagsStr
  } catch (e) {
    // 如果不是 JSON，直接返回原字符串分割
    return tagsStr.split(',')
  }
}

// 获取情感得分颜色
const getSentimentColor = (score) => {
  if (score === null || score === undefined) return '#999'
  if (score > 0.3) return '#67C23A' // 绿色（正面）
  if (score < -0.3) return '#F56C6C' // 红色（负面）
  return '#909399' // 灰色（中性）
}

// 跳转到任务管理页面
const goToTaskManagement = () => {
  router.push('/collector-tasks')
}

onMounted(() => {
  loadTables()
  loadData()
})
</script>

<style scoped lang="scss">
.data-viewer-container {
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

      .header-actions {
        display: flex;
        gap: 10px;
        align-items: center;
      }
    }

    .table-info-icon {
      margin-left: 8px;
      color: #909399;
      cursor: help;
    }

    .filter-bar {
      margin-bottom: 20px;
      padding: 16px;
      background-color: #f5f7fa;
      border-radius: 4px;
    }

    .pagination-bar {
      margin-top: 20px;
      display: flex;
      justify-content: flex-end;
    }
  }

  .news-detail {
    padding: 20px 40px;
    background-color: #f5f7fa;

    .content-text {
      line-height: 1.6;
      white-space: pre-wrap;
      word-break: break-word;
      max-height: 300px;
      overflow-y: auto;
    }

    .raw-data {
      background-color: #282c34;
      color: #abb2bf;
      padding: 12px;
      border-radius: 4px;
      font-family: 'Courier New', Courier, monospace;
      font-size: 12px;
      max-height: 400px;
      overflow-y: auto;
      margin: 0;
    }

    code {
      background-color: #f4f4f5;
      color: #e03e16;
      padding: 2px 6px;
      border-radius: 3px;
      font-family: 'Courier New', Courier, monospace;
      font-size: 12px;
      word-break: break-all;
    }
  }
}
</style>
