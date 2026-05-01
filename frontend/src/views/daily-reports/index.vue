<template>
  <div class="daily-report-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">📰 日报管理</span>
        </div>
      </template>

      <el-tabs v-model="activeTab" class="report-tabs">
        <!-- 日报列表页签 -->
        <el-tab-pane label="📄 日报列表" name="reports">
          <div class="tab-content">
            <div class="filter-bar">
              <el-date-picker
                v-model="dateRange"
                type="daterange"
                range-separator="至"
                start-placeholder="开始日期"
                end-placeholder="结束日期"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                @change="handleDateChange"
              />
              <el-select
                v-model="statusFilter"
                placeholder="状态筛选"
                clearable
                @change="loadReports"
                style="width: 150px; margin-left: 10px;"
              >
                <el-option label="成功" value="success" />
                <el-option label="失败" value="failed" />
              </el-select>
              <el-button @click="loadReports" style="margin-left: 10px;">
                刷新
              </el-button>
            </div>

            <el-table
              :data="reports"
              v-loading="reportsLoading"
              style="width: 100%"
              stripe
            >
              <el-table-column prop="report_date" label="日期" width="120" />
              <el-table-column prop="status" label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.status === 'success' ? 'success' : 'danger'">
                    {{ row.status === 'success' ? '成功' : '失败' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="sectors" label="关注板块" width="200">
                <template #default="{ row }">
                  <el-tag
                    v-for="(sector, index) in parseConfigSnapshot(row).sectors"
                    :key="index"
                    size="small"
                    style="margin-right: 5px; margin-bottom: 3px;"
                  >
                    {{ sector }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="stocks" label="关注股票" width="200">
                <template #default="{ row }">
                  <el-tag
                    v-for="(stock, index) in parseConfigSnapshot(row).stocks"
                    :key="index"
                    size="small"
                    type="info"
                    style="margin-right: 5px; margin-bottom: 3px;"
                  >
                    {{ stock }}
                  </el-tag>
                  <span v-if="!parseConfigSnapshot(row).stocks || parseConfigSnapshot(row).stocks.length === 0" style="color: #909399; font-size: 12px;">
                    无
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="kline_period" label="K 线周期" width="100">
                <template #default="{ row }">
                  {{ getKlinePeriodLabel(parseConfigSnapshot(row).kline_period) }}
                </template>
              </el-table-column>
              <el-table-column prop="kline_pred_len" label="预测长度" width="100">
                <template #default="{ row }">
                  {{ parseConfigSnapshot(row).kline_pred_len || '-' }}天
                </template>
              </el-table-column>
              <el-table-column prop="content_length" label="内容长度" width="120">
                <template #default="{ row }">
                  {{ row.content_length }} 字符
                </template>
              </el-table-column>
              <el-table-column prop="created_at" label="生成时间" width="180">
                <template #default="{ row }">
                  {{ formatDateTime(row.created_at) }}
                </template>
              </el-table-column>
              <el-table-column label="操作" width="180" fixed="right">
                <template #default="{ row }">
                  <el-button size="small" type="primary" @click="viewReport(row.id)">
                    查看
                  </el-button>
                  <el-button 
                    size="small" 
                    type="danger" 
                    @click="deleteReport(row.id)"
                    :loading="deleting === row.id"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>

            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :total="totalReports"
              :page-sizes="[10, 20, 50]"
              layout="total, sizes, prev, pager, next"
              @size-change="loadReports"
              @current-change="loadReports"
              style="margin-top: 20px; justify-content: flex-end;"
            />
          </div>
        </el-tab-pane>

        <!-- 任务配置页签 -->
        <el-tab-pane label="⚙️ 任务配置" name="config">
          <div class="tab-content">
            <el-form
              ref="configFormRef"
              :model="configForm"
              label-width="140px"
              label-position="left"
              size="default"
              v-loading="configLoading"
            >
              <el-alert
                title="日报任务配置"
                type="info"
                :closable="false"
                style="margin-bottom: 20px;"
              >
                <p>配置每日自动生成的股市日报任务。日报将在指定时间自动生成，包含大盘分析、板块解读、个股分析等内容。</p>
              </el-alert>

              <el-form-item label="启用状态">
                <div class="switch-wrapper">
                  <el-switch
                    v-model="configForm.enabled"
                    @change="handleToggle"
                  />
                  <span class="switch-status" :class="configForm.enabled ? 'status-enabled' : 'status-disabled'">
                    {{ configForm.enabled ? '已启用' : '已禁用' }}
                  </span>
                </div>
              </el-form-item>

              <el-form-item label="触发时间">
                <div class="cron-input-wrapper">
                  <el-input
                    v-model="configForm.cron_expression"
                    placeholder="请输入 Cron 表达式，如：0 8 * * *"
                    clearable
                  />
                  <a
                    href="https://crontab.guru/"
                    target="_blank"
                    class="cron-help-link"
                  >
                    <el-icon><Link /></el-icon>
                    Cron 表达式帮助
                  </a>
                </div>
                <div class="form-tip">
                  默认每天早上 8 点生成日报，格式：分 时 日 月 星期。示例：0 8 * * * 表示每天 8:00
                </div>
              </el-form-item>

              <el-form-item label="下次执行时间">
                <span class="next-run-time">
                  {{ configForm.next_run ? formatDateTime(configForm.next_run) : '未计算' }}
                </span>
              </el-form-item>

              <el-divider />

              <el-form-item label="关注板块">
                <el-select
                  v-model="configForm.sectors"
                  multiple
                  filterable
                  allow-create
                  default-first-option
                  placeholder="请输入或选择关注的板块"
                  style="width: 100%;"
                >
                  <el-option
                    v-for="sector in sectorOptions"
                    :key="sector"
                    :label="sector"
                    :value="sector"
                  />
                </el-select>
                <div class="form-tip">
                  可输入自定义板块，或从下拉列表选择。如：沪深 A 股、创业板、科创板、北交所等
                </div>
              </el-form-item>

              <el-form-item label="关注股票">
                <el-select
                  v-model="configForm.stocks"
                  multiple
                  filterable
                  allow-create
                  default-first-option
                  placeholder="请输入或选择关注的股票代码/名称"
                  style="width: 100%;"
                >
                  <el-option
                    v-for="stock in stockOptions"
                    :key="stock.code"
                    :label="`${stock.name} (${stock.code})`"
                    :value="stock.code"
                  />
                </el-select>
                <div class="form-tip">
                  可输入股票代码，如：000001、600519。留空则只分析大盘和板块
                </div>
              </el-form-item>

              <el-divider />

              <el-form-item label="K 线周期">
                <el-select v-model="configForm.kline_period" style="width: 200px;">
                  <el-option label="日线" value="daily" />
                  <el-option label="周线" value="weekly" />
                  <el-option label="月线" value="monthly" />
                </el-select>
                <div class="form-tip">
                  用于个股预测的 K 线数据周期
                </div>
              </el-form-item>

              <el-form-item label="预测长度">
                <el-input-number
                  v-model="configForm.kline_pred_len"
                  :min="1"
                  :max="30"
                  :step="1"
                />
                <span class="unit-text">天</span>
                <div class="form-tip">
                  K 线预测的未来天数
                </div>
              </el-form-item>

              <el-divider />

              <el-form-item label="执行统计">
                <el-descriptions :column="3" border>
                  <el-descriptions-item label="总运行次数">
                    {{ configForm.total_runs || 0 }}
                  </el-descriptions-item>
                  <el-descriptions-item label="成功次数">
                    <span class="success-text">{{ configForm.success_runs || 0 }}</span>
                  </el-descriptions-item>
                  <el-descriptions-item label="失败次数">
                    <span class="failed-text">{{ configForm.failed_runs || 0 }}</span>
                  </el-descriptions-item>
                </el-descriptions>
              </el-form-item>

              <el-form-item label="最后运行时间">
                {{ configForm.last_run ? formatDateTime(configForm.last_run) : '从未运行' }}
              </el-form-item>

              <el-form-item>
                <el-button type="primary" @click="saveConfig" :loading="saving">
                  保存配置
                </el-button>
                <el-button @click="loadConfig">
                  重新加载
                </el-button>
                <el-button type="success" @click="handleGenerate" :loading="generating">
                  立即生成日报
                </el-button>
              </el-form-item>
            </el-form>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 日报详情对话框 -->
    <el-dialog
      v-model="reportDialogVisible"
      title="日报详情"
      width="80%"
      top="5vh"
    >
      <div v-loading="reportDetailLoading" class="report-content">
        <div v-if="currentReport" class="report-header-info">
          <el-descriptions :column="3" border>
            <el-descriptions-item label="日期">{{ currentReport.report_date }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="currentReport.status === 'success' ? 'success' : 'danger'">
                {{ currentReport.status === 'success' ? '成功' : '失败' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="生成时间">{{ formatDateTime(currentReport.created_at) }}</el-descriptions-item>
          </el-descriptions>
        </div>
        <div class="report-body" v-if="currentReport">
          <div class="markdown-content" v-html="renderedContent"></div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Link } from '@element-plus/icons-vue'
import MarkdownIt from 'markdown-it'
import axios from 'axios'
import {
  getDailyReportConfig,
  updateDailyReportConfig,
  toggleDailyReport,
  generateDailyReport,
  getDailyReports,
  getDailyReport
} from '@/api/dailyReports'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

// 初始化 Markdown 渲染器
const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: true,
  breaks: true
})

// 当前激活的标签页
const activeTab = ref('reports')

// 表单引用
const configFormRef = ref(null)

// 加载状态
const configLoading = ref(false)
const saving = ref(false)
const generating = ref(false)
const reportsLoading = ref(false)
const reportDetailLoading = ref(false)
const deleting = ref(null)  // 当前正在删除的日报 ID

// 配置表单
const configForm = reactive({
  enabled: true,
  cron_expression: '0 8 * * *',
  sectors: ['沪深 A 股', '创业板'],
  stocks: [],
  kline_period: 'daily',
  kline_pred_len: 7,
  total_runs: 0,
  success_runs: 0,
  failed_runs: 0,
  last_run: null,
  next_run: null
})

// 板块选项
const sectorOptions = [
  '沪深 A 股',
  '创业板',
  '科创板',
  '北交所',
  '上证 50',
  '沪深 300',
  '中证 500',
  '科技',
  '消费',
  '医药',
  '金融',
  '新能源'
]

// 股票选项（示例，实际可从 API 获取）
const stockOptions = ref([])

// 日报列表
const reports = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const totalReports = ref(0)
const dateRange = ref(null)
const statusFilter = ref(null)

// 对话框
const reportDialogVisible = ref(false)
const currentReport = ref(null)

// 渲染 Markdown 内容
const renderedContent = computed(() => {
  if (!currentReport.value || !currentReport.value.content) {
    return ''
  }
  return md.render(currentReport.value.content)
})

// 格式化日期时间
const formatDateTime = (dateStr) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// 获取状态类型
const getStatusType = (status) => {
  const typeMap = {
    success: 'success',
    failed: 'danger',
    running: 'warning',
    pending: 'info'
  }
  return typeMap[status] || 'info'
}

// 获取状态标签
const getStatusLabel = (status) => {
  const labelMap = {
    success: '成功',
    failed: '失败',
    running: '运行中',
    pending: '等待中'
  }
  return labelMap[status] || status
}

// 解析配置快照
const parseConfigSnapshot = (report) => {
  if (!report) return { sectors: [], stocks: [], kline_period: 'daily', kline_pred_len: 7 }
  
  // 如果已经解析过，直接返回
  if (report.sectors !== undefined) {
    return {
      sectors: report.sectors || [],
      stocks: report.stocks || [],
      kline_period: report.kline_period || 'daily',
      kline_pred_len: report.kline_pred_len || 7
    }
  }
  
  // 否则从 config_snapshot 解析
  let config = { sectors: [], stocks: [], kline_period: 'daily', kline_pred_len: 7 }
  if (report.config_snapshot) {
    try {
      if (typeof report.config_snapshot === 'string') {
        config = JSON.parse(report.config_snapshot)
      } else {
        config = report.config_snapshot
      }
    } catch (e) {
      console.error('解析 config_snapshot 失败:', e)
    }
  }
  return config
}

// 获取 K 线周期标签
const getKlinePeriodLabel = (period) => {
  const labelMap = {
    'daily': '日线',
    'weekly': '周线',
    'monthly': '月线'
  }
  return labelMap[period] || period || '日线'
}

// 加载配置
const loadConfig = async () => {
  configLoading.value = true
  try {
    const res = await getDailyReportConfig()
    if (res.success) {
      Object.assign(configForm, res.data)
    }
  } catch (error) {
    ElMessage.error('加载配置失败：' + (error.message || '未知错误'))
  } finally {
    configLoading.value = false
  }
}

// 保存配置
const saveConfig = async () => {
  if (!configForm.cron_expression) {
    ElMessage.warning('请输入 Cron 表达式')
    return
  }

  saving.value = true
  try {
    const res = await updateDailyReportConfig({
      cron_expression: configForm.cron_expression,
      sectors: configForm.sectors,
      stocks: configForm.stocks,
      kline_period: configForm.kline_period,
      kline_pred_len: configForm.kline_pred_len
    })
    if (res.success) {
      ElMessage.success('配置保存成功')
      await loadConfig()
    }
  } catch (error) {
    ElMessage.error('保存配置失败：' + (error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

// 切换启用状态
const handleToggle = async (enabled) => {
  try {
    const res = await toggleDailyReport(enabled)
    if (res.success) {
      ElMessage.success(res.message)
      await loadConfig()
    }
  } catch (error) {
    configForm.enabled = !enabled
    ElMessage.error('切换状态失败：' + (error.message || '未知错误'))
  }
}

// 立即生成日报
const handleGenerate = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要立即生成日报吗？这可能需要几分钟时间。',
      '确认生成',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'info'
      }
    )

    generating.value = true
    const res = await generateDailyReport()
    if (res.success) {
      ElMessage.success('日报生成任务已提交，请稍后查看结果')
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('触发失败：' + (error.message || '未知错误'))
    }
  } finally {
    generating.value = false
  }
}

// 加载日报列表
const loadReports = async () => {
  reportsLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (statusFilter.value) {
      params.status = statusFilter.value
    }

    const res = await getDailyReports(params)
    if (res.success) {
      reports.value = res.data
      totalReports.value = res.total
    }
  } catch (error) {
    ElMessage.error('加载日报列表失败：' + (error.message || '未知错误'))
  } finally {
    reportsLoading.value = false
  }
}

// 日期范围变化
const handleDateChange = () => {
  currentPage.value = 1
  loadReports()
}

// 查看日报详情
const viewReport = async (id) => {
  reportDetailLoading.value = true
  reportDialogVisible.value = true
  try {
    const res = await getDailyReport(id)
    if (res.success) {
      currentReport.value = res.data
    }
  } catch (error) {
    ElMessage.error('加载日报详情失败：' + (error.message || '未知错误'))
  } finally {
    reportDetailLoading.value = false
  }
}

// 删除日报
const deleteReport = async (id) => {
  try {
    await ElMessageBox.confirm(
      '确定要删除这条日报吗？删除后无法恢复。',
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    
    deleting.value = id
    try {
      const response = await axios.delete(`${API_BASE}/api/daily-reports/reports/${id}`)
      
      if (response.data.success) {
        ElMessage.success('日报删除成功')
        // 重新加载列表
        await loadReports()
      } else {
        ElMessage.error('删除失败：' + (response.data.message || '未知错误'))
      }
    } catch (error) {
      if (error.response?.status === 404) {
        ElMessage.error('日报不存在')
      } else {
        ElMessage.error('删除失败：' + (error.message || '未知错误'))
      }
    } finally {
      deleting.value = null
    }
  } catch {
    // 用户取消删除
  }
}

// 初始化
onMounted(() => {
  loadConfig()
  loadReports()
})
</script>

<style scoped>
.daily-report-container {
  padding: 0;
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

.tab-content {
  padding: 20px 0;
}

.filter-bar {
  display: flex;
  align-items: center;
  margin-bottom: 20px;
}

.cron-input-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}

.switch-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}

.switch-status {
  font-size: 14px;
  font-weight: bold;
}

.status-enabled {
  color: #67C23A;
}

.status-disabled {
  color: #909399;
}

.cron-help-link {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #409EFF;
  text-decoration: none;
  white-space: nowrap;
  font-size: 14px;
}

.cron-help-link:hover {
  color: #66b1ff;
}

.form-tip {
  color: #909399;
  font-size: 12px;
  margin-top: 4px;
}

.unit-text {
  margin-left: 8px;
  color: #606266;
}

.next-run-time {
  color: #409EFF;
  font-weight: bold;
}

.success-text {
  color: #67C23A;
  font-weight: bold;
}

.failed-text {
  color: #F56C6C;
  font-weight: bold;
}

.report-header-info {
  margin-bottom: 20px;
}

.report-body {
  max-height: 70vh;
  overflow-y: auto;
  padding: 20px;
}

.markdown-content {
  font-family: 'Microsoft YaHei', 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB', Arial, sans-serif;
  font-size: 14px;
  line-height: 1.8;
  color: #2c3e50;
}

.markdown-content h1,
.markdown-content h2,
.markdown-content h3,
.markdown-content h4,
.markdown-content h5,
.markdown-content h6 {
  margin-top: 24px;
  margin-bottom: 16px;
  font-weight: 600;
  line-height: 1.25;
  color: #1a202c;
}

.markdown-content h1 {
  font-size: 24px;
  padding-bottom: 0.3em;
  border-bottom: 1px solid #eaecef;
}

.markdown-content h2 {
  font-size: 20px;
  padding-bottom: 0.3em;
  border-bottom: 1px solid #eaecef;
}

.markdown-content h3 {
  font-size: 16px;
}

.markdown-content h4 {
  font-size: 14px;
}

.markdown-content p {
  margin-top: 0;
  margin-bottom: 16px;
}

.markdown-content a {
  color: #409EFF;
  text-decoration: none;
}

.markdown-content a:hover {
  text-decoration: underline;
}

.markdown-content ul,
.markdown-content ol {
  padding-left: 2em;
  margin-top: 0;
  margin-bottom: 16px;
}

.markdown-content li {
  margin-top: 4px;
  margin-bottom: 4px;
}

.markdown-content li > ul,
.markdown-content li > ol {
  margin-top: 0;
  margin-bottom: 0;
}

.markdown-content code {
  padding: 0.2em 0.4em;
  margin: 0;
  font-size: 85%;
  background-color: #f6f8fa;
  border-radius: 3px;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
}

.markdown-content pre {
  padding: 16px;
  overflow: auto;
  font-size: 85%;
  line-height: 1.45;
  background-color: #f6f8fa;
  border-radius: 3px;
}

.markdown-content pre code {
  display: inline;
  padding: 0;
  margin: 0;
  overflow: visible;
  line-height: inherit;
  word-wrap: normal;
  background-color: transparent;
  border: 0;
}

.markdown-content blockquote {
  padding: 0 1em;
  color: #6a737d;
  border-left: 0.25em solid #dfe2e5;
  margin: 0 0 16px 0;
}

.markdown-content table {
  display: block;
  width: 100%;
  overflow: auto;
  margin-top: 0;
  margin-bottom: 16px;
  border-spacing: 0;
  border-collapse: collapse;
}

.markdown-content table th {
  font-weight: 600;
  padding: 6px 13px;
  border: 1px solid #dfe2e5;
  background-color: #f6f8fa;
}

.markdown-content table td {
  padding: 6px 13px;
  border: 1px solid #dfe2e5;
}

.markdown-content table tr {
  background-color: #fff;
  border-top: 1px solid #c6cbd1;
}

.markdown-content table tr:nth-child(2n) {
  background-color: #f6f8fa;
}

.markdown-content hr {
  height: 0.25em;
  padding: 0;
  margin: 24px 0;
  background-color: #e1e4e8;
  border: 0;
}

.markdown-content strong {
  font-weight: 600;
  color: #24292e;
}

.markdown-content img {
  max-width: 100%;
  box-sizing: content-box;
  background-color: #fff;
}
</style>
