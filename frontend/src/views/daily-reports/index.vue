<template>
  <div class="p-6 space-y-4">
    <div>
      <h1 class="text-lg font-semibold">日报管理</h1>
      <p class="text-sm text-muted-foreground mt-0.5">查看和配置每日股市分析日报</p>
    </div>

    <Tabs v-model="activeTab">
      <TabsList>
        <TabsTrigger value="reports">日报列表</TabsTrigger>
        <TabsTrigger value="config">任务配置</TabsTrigger>
      </TabsList>

      <!-- Reports Tab -->
      <TabsContent value="reports">
        <Card>
          <div class="p-4 space-y-4">
            <!-- Filters -->
            <div class="flex flex-wrap gap-3 items-center">
              <input type="date" v-model="dateStart" class="flex h-9 rounded-md border border-input bg-background px-3 py-1 text-sm" placeholder="开始日期" />
              <span class="text-muted-foreground text-sm">至</span>
              <input type="date" v-model="dateEnd" class="flex h-9 rounded-md border border-input bg-background px-3 py-1 text-sm" placeholder="结束日期" @change="handleDateChange" />
              <Select v-model="statusFilter" @change="loadReports" class="w-36">
                <option value="">全部状态</option>
                <option value="success">成功</option>
                <option value="failed">失败</option>
              </Select>
              <Button variant="outline" size="sm" @click="loadReports">刷新</Button>
            </div>

            <!-- Table -->
            <div class="rounded-md border border-border overflow-auto">
              <table class="w-full text-sm">
                <thead class="bg-muted/50">
                  <tr>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground">日期</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-20">状态</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground">关注板块</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground">关注股票</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-20">K 线</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-20">预测长度</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-28">内容长度</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-36">生成时间</th>
                    <th class="px-4 py-2 text-left font-medium text-muted-foreground w-28">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="reportsLoading">
                    <td colspan="9" class="px-4 py-8 text-center text-muted-foreground">加载中...</td>
                  </tr>
                  <tr v-else-if="!reports.length">
                    <td colspan="9" class="px-4 py-8 text-center text-muted-foreground">暂无数据</td>
                  </tr>
                  <tr v-for="row in reports" :key="row.id" class="border-t border-border hover:bg-muted/30">
                    <td class="px-4 py-2 font-medium">{{ row.report_date }}</td>
                    <td class="px-4 py-2">
                      <Badge :variant="row.status === 'success' ? 'success' : 'destructive'">{{ row.status === 'success' ? '成功' : '失败' }}</Badge>
                    </td>
                    <td class="px-4 py-2">
                      <div class="flex flex-wrap gap-1">
                        <Badge v-for="(s, i) in parseConfigSnapshot(row).sectors" :key="i" variant="secondary" class="text-xs">{{ s }}</Badge>
                      </div>
                    </td>
                    <td class="px-4 py-2">
                      <div class="flex flex-wrap gap-1">
                        <Badge v-for="(s, i) in parseConfigSnapshot(row).stocks" :key="i" variant="outline" class="text-xs">{{ s }}</Badge>
                        <span v-if="!parseConfigSnapshot(row).stocks?.length" class="text-xs text-muted-foreground">无</span>
                      </div>
                    </td>
                    <td class="px-4 py-2 text-xs text-muted-foreground">{{ getKlinePeriodLabel(parseConfigSnapshot(row).kline_period) }}</td>
                    <td class="px-4 py-2 text-xs text-muted-foreground">{{ parseConfigSnapshot(row).kline_pred_len || '-' }}天</td>
                    <td class="px-4 py-2 text-xs text-muted-foreground">{{ row.content_length }} 字符</td>
                    <td class="px-4 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.created_at) }}</td>
                    <td class="px-4 py-2">
                      <div class="flex gap-1">
                        <Button size="sm" variant="outline" @click="viewReport(row.id)" class="h-6 px-2 text-xs">查看</Button>
                        <Button size="sm" variant="destructive" @click="deleteReport(row.id)" :loading="deleting === row.id" class="h-6 px-2 text-xs">删除</Button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Pagination -->
            <div class="flex items-center justify-between text-sm text-muted-foreground">
              <span>共 {{ totalReports }} 条</span>
              <div class="flex gap-2">
                <Button size="sm" variant="outline" :disabled="currentPage <= 1" @click="currentPage--; loadReports()">上一页</Button>
                <span class="flex items-center px-2">第 {{ currentPage }} 页</span>
                <Button size="sm" variant="outline" :disabled="currentPage * pageSize >= totalReports" @click="currentPage++; loadReports()">下一页</Button>
              </div>
            </div>
          </div>
        </Card>
      </TabsContent>

      <!-- Config Tab -->
      <TabsContent value="config">
        <Card>
          <div class="p-4 space-y-4">
            <div class="p-3 bg-muted/30 rounded-md text-sm text-muted-foreground">
              配置每日自动生成的股市日报任务。日报将在指定时间自动生成，包含大盘分析、板块解读、个股分析等内容。
            </div>

            <div class="grid grid-cols-4 items-center gap-4">
              <Label class="text-right">启用状态</Label>
              <div class="col-span-3 flex items-center gap-3">
                <Switch v-model="configForm.enabled" @change="handleToggle" />
                <span :class="configForm.enabled ? 'text-success' : 'text-muted-foreground'" class="font-medium text-sm">{{ configForm.enabled ? '已启用' : '已禁用' }}</span>
              </div>
            </div>

            <div class="grid grid-cols-4 items-center gap-4">
              <Label class="text-right">触发时间</Label>
              <div class="col-span-3">
                <div class="flex gap-2">
                  <Input v-model="configForm.cron_expression" placeholder="0 8 * * *" class="flex-1" />
                  <a href="https://crontab.guru/" target="_blank" class="inline-flex items-center text-sm text-primary hover:underline">帮助</a>
                </div>
                <p class="text-xs text-muted-foreground mt-1">默认每天早上 8 点，格式：分 时 日 月 星期</p>
              </div>
            </div>

            <div class="grid grid-cols-4 items-center gap-4">
              <Label class="text-right">下次执行</Label>
              <div class="col-span-3 text-sm text-primary font-medium">{{ configForm.next_run ? formatDateTime(configForm.next_run) : '未计算' }}</div>
            </div>

            <Separator />

            <div class="grid grid-cols-4 items-start gap-4">
              <Label class="text-right pt-2">关注板块</Label>
              <div class="col-span-3">
                <div class="flex flex-wrap gap-2 mb-2">
                  <Badge v-for="s in configForm.sectors" :key="s" variant="secondary" class="cursor-pointer" @click="removeSector(s)">
                    {{ s }} ×
                  </Badge>
                </div>
                <Select @change="addSector" class="w-full">
                  <option value="">添加板块...</option>
                  <option v-for="s in sectorOptions.filter(x => !configForm.sectors.includes(x))" :key="s" :value="s">{{ s }}</option>
                </Select>
              </div>
            </div>

            <div class="grid grid-cols-4 items-start gap-4">
              <Label class="text-right pt-2">关注股票</Label>
              <div class="col-span-3">
                <div class="flex flex-wrap gap-2 mb-2">
                  <Badge v-for="s in configForm.stocks" :key="s" variant="outline" class="cursor-pointer" @click="removeStock(s)">
                    {{ s }} ×
                  </Badge>
                </div>
                <Input v-model="newStock" placeholder="输入股票代码后按 Enter" @keyup.enter="addStock" />
                <p class="text-xs text-muted-foreground mt-1">输入股票代码，如：000001。留空则只分析大盘和板块</p>
              </div>
            </div>

            <Separator />

            <div class="grid grid-cols-4 items-center gap-4">
              <Label class="text-right">K 线周期</Label>
              <div class="col-span-3">
                <Select v-model="configForm.kline_period" class="w-48">
                  <option value="daily">日线</option>
                  <option value="weekly">周线</option>
                  <option value="monthly">月线</option>
                </Select>
              </div>
            </div>

            <div class="grid grid-cols-4 items-center gap-4">
              <Label class="text-right">预测长度</Label>
              <div class="col-span-3 flex items-center gap-2">
                <input type="number" v-model.number="configForm.kline_pred_len" min="1" max="30" class="flex h-9 w-24 rounded-md border border-input bg-background px-3 py-1 text-sm" />
                <span class="text-sm text-muted-foreground">天</span>
              </div>
            </div>

            <Separator />

            <div class="grid grid-cols-4 items-start gap-4">
              <Label class="text-right pt-2">执行统计</Label>
              <div class="col-span-3 grid grid-cols-3 gap-3">
                <div class="text-center p-2 bg-muted/30 rounded">
                  <div class="text-xs text-muted-foreground">总运行</div>
                  <div class="font-bold tabular-nums">{{ configForm.total_runs || 0 }}</div>
                </div>
                <div class="text-center p-2 bg-muted/30 rounded">
                  <div class="text-xs text-muted-foreground">成功</div>
                  <div class="font-bold tabular-nums text-success">{{ configForm.success_runs || 0 }}</div>
                </div>
                <div class="text-center p-2 bg-muted/30 rounded">
                  <div class="text-xs text-muted-foreground">失败</div>
                  <div class="font-bold tabular-nums text-destructive">{{ configForm.failed_runs || 0 }}</div>
                </div>
              </div>
            </div>

            <div class="flex gap-3 pt-2">
              <Button @click="saveConfig" :loading="saving">保存配置</Button>
              <Button variant="outline" @click="loadConfig">重新加载</Button>
              <Button variant="success" @click="handleGenerate" :loading="generating">立即生成日报</Button>
            </div>
          </div>
        </Card>
      </TabsContent>
    </Tabs>

    <!-- Report Detail Dialog -->
    <Dialog v-model="reportDialogVisible">
      <DialogContent class="max-w-4xl max-h-[90vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>日报详情</DialogTitle>
        </DialogHeader>
        <div class="overflow-y-auto flex-1">
          <div v-if="currentReport" class="space-y-4">
            <div class="grid grid-cols-3 gap-3 text-sm">
              <div class="p-2 bg-muted/30 rounded"><div class="text-xs text-muted-foreground">日期</div><div class="font-medium">{{ currentReport.report_date }}</div></div>
              <div class="p-2 bg-muted/30 rounded"><div class="text-xs text-muted-foreground">状态</div><Badge :variant="currentReport.status === 'success' ? 'success' : 'destructive'">{{ currentReport.status === 'success' ? '成功' : '失败' }}</Badge></div>
              <div class="p-2 bg-muted/30 rounded"><div class="text-xs text-muted-foreground">生成时间</div><div class="font-medium text-xs">{{ formatDateTime(currentReport.created_at) }}</div></div>
            </div>
            <div class="markdown-content prose prose-sm dark:prose-invert max-w-none" v-html="renderedContent" />
          </div>
          <div v-else class="py-8 text-center text-muted-foreground">加载中...</div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="reportDialogVisible = false">关闭</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import {
  Button, Badge, Card, Tabs, TabsList, TabsTrigger, TabsContent,
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
  Input, Label, Separator, Select, Switch
} from '@/components/ui'
import MarkdownIt from 'markdown-it'
import axios from 'axios'
import { getDailyReportConfig, updateDailyReportConfig, toggleDailyReport, generateDailyReport, getDailyReports, getDailyReport } from '@/api/dailyReports'

const { toast } = useToast()
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'
const md = new MarkdownIt({ html: true, linkify: true, typographer: true, breaks: true })

const activeTab = ref('reports')
const configLoading = ref(false)
const saving = ref(false)
const generating = ref(false)
const reportsLoading = ref(false)
const reportDetailLoading = ref(false)
const deleting = ref(null)

const configForm = reactive({ enabled: true, cron_expression: '0 8 * * *', sectors: ['沪深 A 股', '创业板'], stocks: [], kline_period: 'daily', kline_pred_len: 7, total_runs: 0, success_runs: 0, failed_runs: 0, last_run: null, next_run: null })
const sectorOptions = ['沪深 A 股', '创业板', '科创板', '北交所', '上证 50', '沪深 300', '中证 500', '科技', '消费', '医药', '金融', '新能源']

const reports = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const totalReports = ref(0)
const dateStart = ref('')
const dateEnd = ref('')
const statusFilter = ref('')
const reportDialogVisible = ref(false)
const currentReport = ref(null)
const newStock = ref('')

const renderedContent = computed(() => {
  if (!currentReport.value?.content) return ''
  return md.render(currentReport.value.content)
})

const removeSector = (s) => { configForm.sectors = configForm.sectors.filter(x => x !== s) }
const addSector = (val) => { if (val && !configForm.sectors.includes(val)) configForm.sectors.push(val) }
const removeStock = (s) => { configForm.stocks = configForm.stocks.filter(x => x !== s) }
const addStock = () => { const s = newStock.value.trim(); if (s && !configForm.stocks.includes(s)) { configForm.stocks.push(s); newStock.value = '' } }

const formatDateTime = (d) => { if (!d) return '-'; return new Date(d).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }) }
const getKlinePeriodLabel = (p) => ({ daily: '日线', weekly: '周线', monthly: '月线' }[p] || p || '日线')
const parseConfigSnapshot = (report) => {
  if (!report) return { sectors: [], stocks: [], kline_period: 'daily', kline_pred_len: 7 }
  if (report.sectors !== undefined) return { sectors: report.sectors || [], stocks: report.stocks || [], kline_period: report.kline_period || 'daily', kline_pred_len: report.kline_pred_len || 7 }
  let config = { sectors: [], stocks: [], kline_period: 'daily', kline_pred_len: 7 }
  if (report.config_snapshot) {
    try { config = typeof report.config_snapshot === 'string' ? JSON.parse(report.config_snapshot) : report.config_snapshot } catch (e) {}
  }
  return config
}

const loadConfig = async () => {
  configLoading.value = true
  try { const res = await getDailyReportConfig(); if (res.success) Object.assign(configForm, res.data) }
  catch (e) { toast({ title: '加载配置失败', variant: 'destructive' }) }
  finally { configLoading.value = false }
}

const saveConfig = async () => {
  if (!configForm.cron_expression) { toast({ title: '请输入 Cron 表达式', variant: 'destructive' }); return }
  saving.value = true
  try {
    const res = await updateDailyReportConfig({ cron_expression: configForm.cron_expression, sectors: configForm.sectors, stocks: configForm.stocks, kline_period: configForm.kline_period, kline_pred_len: configForm.kline_pred_len })
    if (res.success) { toast({ title: '配置保存成功' }); await loadConfig() }
  } catch (e) { toast({ title: '保存失败', variant: 'destructive' }) }
  finally { saving.value = false }
}

const handleToggle = async (val) => {
  try {
    const res = await toggleDailyReport(val)
    if (res.success) { toast({ title: res.message }); await loadConfig() }
  } catch (e) { configForm.enabled = !val; toast({ title: '切换失败', variant: 'destructive' }) }
}

const handleGenerate = async () => {
  if (!confirm('确定要立即生成日报吗？这可能需要几分钟时间。')) return
  generating.value = true
  try {
    const res = await generateDailyReport()
    if (res.success) toast({ title: '日报生成任务已提交' })
  } catch (e) { toast({ title: '触发失败', variant: 'destructive' }) }
  finally { generating.value = false }
}

const loadReports = async () => {
  reportsLoading.value = true
  try {
    const params = { page: currentPage.value, page_size: pageSize.value }
    if (dateStart.value) params.start_date = dateStart.value
    if (dateEnd.value) params.end_date = dateEnd.value
    if (statusFilter.value) params.status = statusFilter.value
    const res = await getDailyReports(params)
    if (res.success) { reports.value = res.data; totalReports.value = res.total }
  } catch (e) { toast({ title: '加载失败', variant: 'destructive' }) }
  finally { reportsLoading.value = false }
}

const handleDateChange = () => { currentPage.value = 1; loadReports() }

const viewReport = async (id) => {
  reportDetailLoading.value = true
  reportDialogVisible.value = true
  try {
    const res = await getDailyReport(id)
    if (res.success) currentReport.value = res.data
  } catch (e) { toast({ title: '加载详情失败', variant: 'destructive' }) }
  finally { reportDetailLoading.value = false }
}

const deleteReport = async (id) => {
  if (!confirm('确定要删除这条日报吗？')) return
  deleting.value = id
  try {
    const response = await axios.delete(`${API_BASE}/api/daily-reports/reports/${id}`)
    if (response.data.success) { toast({ title: '日报删除成功' }); await loadReports() }
    else toast({ title: '删除失败', variant: 'destructive' })
  } catch (e) { toast({ title: '删除失败', variant: 'destructive' }) }
  finally { deleting.value = null }
}

onMounted(() => { loadConfig(); loadReports() })
</script>

<style scoped>
.markdown-content :deep(h1), .markdown-content :deep(h2), .markdown-content :deep(h3) { font-weight: 600; margin-top: 1rem; margin-bottom: 0.5rem; }
.markdown-content :deep(h1) { font-size: 1.25rem; }
.markdown-content :deep(h2) { font-size: 1.1rem; }
.markdown-content :deep(p) { margin: 0.5rem 0; line-height: 1.7; }
.markdown-content :deep(ul), .markdown-content :deep(ol) { padding-left: 1.5rem; margin: 0.5rem 0; }
.markdown-content :deep(code) { background: hsl(var(--muted)); padding: 0.1em 0.4em; border-radius: 3px; font-size: 0.85em; }
.markdown-content :deep(pre) { background: #1e1e1e; color: #d4d4d4; padding: 1rem; border-radius: 6px; overflow-x: auto; }
.markdown-content :deep(table) { width: 100%; border-collapse: collapse; margin: 0.75rem 0; }
.markdown-content :deep(th), .markdown-content :deep(td) { border: 1px solid hsl(var(--border)); padding: 0.4rem 0.75rem; }
.markdown-content :deep(th) { background: hsl(var(--muted)); font-weight: 600; }
</style>
