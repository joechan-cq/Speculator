<template>
  <div class="p-6 space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">任务管理</h1>
        <p class="text-sm text-muted-foreground mt-0.5">管理新闻采集与情绪分析任务</p>
      </div>
    </div>

    <!-- Tabs -->
    <Tabs v-model="activeTab">
      <TabsList>
        <TabsTrigger value="collector">新闻采集任务</TabsTrigger>
        <TabsTrigger value="sentiment">情绪分析任务</TabsTrigger>
      </TabsList>

      <!-- Collector Tasks Tab -->
      <TabsContent value="collector">
        <Card>
          <div class="p-4">
            <div class="flex items-center justify-between mb-4">
              <h2 class="font-semibold">新闻采集任务</h2>
              <Button @click="createTask" size="sm">
                <Plus class="w-4 h-4 mr-1" />
                新建任务
              </Button>
            </div>

            <!-- Stats summary -->
            <div v-if="statsSummary" class="grid grid-cols-4 divide-x divide-border border border-border rounded-lg mb-4 overflow-hidden">
              <div class="text-center p-3">
                <div class="text-xs text-muted-foreground">总任务数</div>
                <div class="text-xl font-bold tabular-nums mt-0.5">{{ statsSummary.total_tasks }}</div>
              </div>
              <div class="text-center p-3">
                <div class="text-xs text-muted-foreground">运行中</div>
                <div class="text-xl font-bold tabular-nums text-success mt-0.5">{{ statsSummary.running_tasks || 0 }}</div>
              </div>
              <div class="text-center p-3">
                <div class="text-xs text-muted-foreground">等待中</div>
                <div class="text-xl font-bold tabular-nums text-warning mt-0.5">{{ statsSummary.pending_tasks || 0 }}</div>
              </div>
              <div class="text-center p-3">
                <div class="text-xs text-muted-foreground">成功率</div>
                <div :class="['text-xl font-bold tabular-nums mt-0.5', statsSummary.success_rate >= 90 ? 'text-success' : statsSummary.success_rate >= 70 ? 'text-warning' : 'text-destructive']">{{ statsSummary.success_rate }}%</div>
              </div>
            </div>

            <!-- Table -->
            <div class="rounded-md border border-border overflow-auto">
              <table class="w-full text-sm">
                <thead class="bg-muted/50">
                  <tr>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground">任务名称</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">类型</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground">目标</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-36">下次运行</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">状态</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-24">运行状态</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground">统计</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-36">最后运行</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-72">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="loading">
                    <td colspan="9" class="px-3 py-8 text-center text-muted-foreground">加载中...</td>
                  </tr>
                  <tr v-else-if="!tasks.length">
                    <td colspan="9" class="px-3 py-8 text-center text-muted-foreground">暂无数据</td>
                  </tr>
                  <tr v-for="row in tasks" :key="row.id" class="border-t border-border hover:bg-muted/30">
                    <td class="px-3 py-2 font-medium">{{ row.name }}</td>
                    <td class="px-3 py-2">
                      <Badge :variant="getTypeVariant(row.task_type)">{{ getTypeLabel(row.task_type) }}</Badge>
                    </td>
                    <td class="px-3 py-2 text-muted-foreground">{{ row.target_name }}</td>
                    <td class="px-3 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.next_run) }}</td>
                    <td class="px-3 py-2">
                      <Badge :variant="row.enabled ? 'success' : 'secondary'">{{ row.enabled ? '已启用' : '已禁用' }}</Badge>
                    </td>
                    <td class="px-3 py-2">
                      <Badge :variant="getStatusVariant(row)">{{ getStatusLabel(row) }}</Badge>
                    </td>
                    <td class="px-3 py-2 text-xs text-muted-foreground">
                      运行:{{ row.total_runs }} 采集:{{ row.total_collected }}
                    </td>
                    <td class="px-3 py-2 text-xs text-muted-foreground">{{ row.last_run ? formatDateTime(row.last_run) : '从未' }}</td>
                    <td class="px-3 py-2">
                      <div class="flex gap-1 flex-wrap">
                        <Button size="sm" variant="success" @click="runTask(row)" :disabled="!row.enabled" class="h-6 px-2 text-xs">执行</Button>
                        <Button size="sm" variant="warning" @click="cancelTask(row)" :disabled="!row.is_running" class="h-6 px-2 text-xs">取消</Button>
                        <Button size="sm" variant="outline" @click="editTask(row)" class="h-6 px-2 text-xs">编辑</Button>
                        <Button size="sm" :variant="row.enabled ? 'warning' : 'success'" @click="toggleEnable(row)" class="h-6 px-2 text-xs">{{ row.enabled ? '禁用' : '启用' }}</Button>
                        <Button size="sm" variant="destructive" @click="deleteTask(row)" class="h-6 px-2 text-xs">删除</Button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      </TabsContent>

      <!-- Sentiment Tasks Tab -->
      <TabsContent value="sentiment">
        <Card>
          <div class="p-4">
            <div class="flex items-center justify-between mb-4">
              <h2 class="font-semibold">情绪分析任务</h2>
              <Button @click="createSentimentTask" size="sm">
                <Plus class="w-4 h-4 mr-1" />
                新建任务
              </Button>
            </div>

            <div class="rounded-md border border-border overflow-auto">
              <table class="w-full text-sm">
                <thead class="bg-muted/50">
                  <tr>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground">任务名称</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground">描述</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">状态</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-24">运行状态</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">时间范围</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-20">批次大小</th>
                    <th class="px-3 py-2 text-left font-medium text-muted-foreground w-72">操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="loading">
                    <td colspan="7" class="px-3 py-8 text-center text-muted-foreground">加载中...</td>
                  </tr>
                  <tr v-else-if="!sentimentTasks.length">
                    <td colspan="7" class="px-3 py-8 text-center text-muted-foreground">暂无数据</td>
                  </tr>
                  <tr v-for="row in sentimentTasks" :key="row.id" class="border-t border-border hover:bg-muted/30">
                    <td class="px-3 py-2 font-medium">{{ row.name }}</td>
                    <td class="px-3 py-2 text-muted-foreground text-xs max-w-xs truncate">{{ row.description }}</td>
                    <td class="px-3 py-2">
                      <Badge :variant="row.enabled ? 'success' : 'secondary'">{{ row.enabled ? '已启用' : '已禁用' }}</Badge>
                    </td>
                    <td class="px-3 py-2">
                      <Badge :variant="row.is_running ? 'success' : (row.enabled ? 'warning' : 'secondary')">
                        {{ row.is_running ? '运行中' : (row.enabled ? '等待中' : '空闲') }}
                      </Badge>
                    </td>
                    <td class="px-3 py-2 text-muted-foreground text-xs">{{ row.time_range_hours ? `${row.time_range_hours}小时` : '不限' }}</td>
                    <td class="px-3 py-2 text-muted-foreground text-xs">{{ row.batch_size }}</td>
                    <td class="px-3 py-2">
                      <div class="flex gap-1 flex-wrap">
                        <Button size="sm" variant="success" @click="runSentimentTask(row)" :disabled="!row.enabled" class="h-6 px-2 text-xs">执行</Button>
                        <Button size="sm" variant="warning" @click="cancelSentimentTask(row)" :disabled="!row.is_running" class="h-6 px-2 text-xs">取消</Button>
                        <Button size="sm" variant="outline" @click="editSentimentTask(row)" class="h-6 px-2 text-xs">编辑</Button>
                        <Button size="sm" :variant="row.enabled ? 'warning' : 'success'" @click="toggleSentimentEnable(row)" class="h-6 px-2 text-xs">{{ row.enabled ? '禁用' : '启用' }}</Button>
                        <Button size="sm" variant="destructive" @click="deleteSentimentTask(row)" class="h-6 px-2 text-xs">删除</Button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      </TabsContent>
    </Tabs>

    <!-- Create/Edit Task Dialog -->
    <Dialog v-model="dialogVisible" @close="resetForm">
      <DialogContent class="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{{ isEdit ? '编辑任务' : '新建任务' }}</DialogTitle>
        </DialogHeader>
        <div class="space-y-4 py-2">
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">任务名称 *</Label>
            <Input v-model="form.name" placeholder="如：茅台新闻采集" class="col-span-3" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">任务类型 *</Label>
            <div class="col-span-3">
              <Select v-model="form.task_type" :disabled="isEdit" @change="handleTaskTypeChange" class="w-full">
                <option value="stock">个股新闻</option>
                <option value="sector">板块新闻</option>
                <option value="market">市场新闻</option>
                <option value="announcement">交易所公告</option>
              </Select>
            </div>
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">任务描述</Label>
            <Textarea v-model="form.description" placeholder="任务描述（可选）" class="col-span-3" :rows="2" />
          </div>
          <div v-if="form.task_type === 'stock'" class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">股票代码 *</Label>
            <Input v-model="form.target_code" placeholder="如：600519" class="col-span-3" />
          </div>
          <div v-if="form.task_type === 'sector'" class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">板块名称 *</Label>
            <Input v-model="form.target_name" placeholder="如：半导体" class="col-span-3" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">Cron 表达式</Label>
            <div class="col-span-3">
              <Input v-model="form.cron_expression" placeholder="如：0 */2 * * *（每 2 小时）" />
              <p class="text-xs text-muted-foreground mt-1">留空表示手动执行</p>
            </div>
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">重试次数</Label>
            <input type="number" v-model.number="form.retry_times" min="0" max="10" class="col-span-3 flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">重试间隔(秒)</Label>
            <input type="number" v-model.number="form.retry_interval" min="10" step="10" class="col-span-3 flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="dialogVisible = false">取消</Button>
          <Button @click="submitForm" :loading="submitting">{{ isEdit ? '保存' : '创建' }}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <!-- Sentiment Task Dialog -->
    <Dialog v-model="sentimentDialogVisible" @close="resetSentimentForm">
      <DialogContent class="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{{ isSentimentEdit ? '编辑情绪分析任务' : '新建情绪分析任务' }}</DialogTitle>
        </DialogHeader>
        <div class="space-y-4 py-2">
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">任务名称 *</Label>
            <Input v-model="sentimentForm.name" placeholder="如：新闻情绪分析" class="col-span-3" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">任务描述</Label>
            <Textarea v-model="sentimentForm.description" placeholder="描述（可选）" class="col-span-3" :rows="2" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">时间范围(小时)</Label>
            <div class="col-span-3">
              <input type="number" v-model.number="sentimentForm.time_range_hours" min="0" max="720" class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
              <p class="text-xs text-muted-foreground mt-1">分析最近 N 小时内的新闻（0 表示不限）</p>
            </div>
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">批次大小</Label>
            <input type="number" v-model.number="sentimentForm.batch_size" min="1" max="100" class="col-span-3 flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>
          <div class="grid grid-cols-4 items-center gap-3">
            <Label class="text-right">Cron 表达式</Label>
            <Input v-model="sentimentForm.cron_expression" placeholder="如：0 */2 * * *" class="col-span-3" />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="sentimentDialogVisible = false">取消</Button>
          <Button @click="submitSentimentForm" :loading="submitting">{{ isSentimentEdit ? '保存' : '创建' }}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, computed } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import { Plus } from 'lucide-vue-next'
import {
  Button, Badge, Card, Tabs, TabsList, TabsTrigger, TabsContent,
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
  Input, Label, Textarea, Select
} from '@/components/ui'
import axios from 'axios'
import wsService from '@/services/websocket'

const { toast } = useToast()
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

let wsUnsubscribe = null
const loading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const activeTab = ref('collector')
const tasks = ref([])
const sentimentTasks = ref([])
const statsSummary = ref(null)
const sentimentDialogVisible = ref(false)
const isSentimentEdit = ref(false)

const sentimentForm = reactive({ id: null, name: '', description: '', time_range_hours: 24, batch_size: 20, cron_expression: '' })
const form = reactive({ name: '', task_type: 'stock', description: '', target_code: '', target_name: '', cron_expression: '', retry_times: 3, retry_interval: 60, data_sources: ['eastmoney'] })

const handleTaskTypeChange = (type) => {
  form.data_sources = type === 'market' ? ['eastmoney_all'] : ['eastmoney']
}

const loadTasks = async () => {
  loading.value = true
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/list`)
    tasks.value = response.data
    loadStatsSummary()
  } catch (error) {
    toast({ title: '加载任务列表失败', variant: 'destructive' })
  } finally {
    loading.value = false
  }
}

const loadStatsSummary = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/collector-tasks/stats/summary`)
    statsSummary.value = response.data
  } catch (error) {}
}

const loadSentimentTasks = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/sentiment-tasks/configs`, { params: { page: 1, page_size: 100 } })
    if (response.data.success) sentimentTasks.value = response.data.data
  } catch (error) {}
}

const createTask = () => { isEdit.value = false; dialogVisible.value = true }

const editTask = (row) => {
  isEdit.value = true
  form.id = row.id; form.name = row.name; form.task_type = row.task_type; form.description = row.description || ''
  form.target_code = row.target_code || ''; form.target_name = row.target_name || ''
  form.cron_expression = row.cron_expression || ''; form.retry_times = row.retry_times; form.retry_interval = row.retry_interval
  form.data_sources = (row.data_sources && row.data_sources.length > 0) ? row.data_sources : (row.task_type === 'market' ? ['eastmoney_all'] : ['eastmoney'])
  dialogVisible.value = true
}

const createSentimentTask = () => { isSentimentEdit.value = false; resetSentimentForm(); sentimentDialogVisible.value = true }

const editSentimentTask = (row) => {
  isSentimentEdit.value = true
  sentimentForm.id = row.id; sentimentForm.name = row.name; sentimentForm.description = row.description || ''
  sentimentForm.time_range_hours = row.time_range_hours || 24; sentimentForm.batch_size = row.batch_size || 20; sentimentForm.cron_expression = row.cron_expression || ''
  sentimentDialogVisible.value = true
}

const deleteSentimentTask = async (row) => {
  if (!confirm(`确定要删除情绪分析任务"${row.name}"吗？`)) return
  try {
    await axios.delete(`${API_BASE}/api/sentiment-tasks/configs/${row.id}`)
    toast({ title: '删除成功' })
    loadSentimentTasks()
  } catch (error) {
    toast({ title: '删除失败', description: error.response?.data?.detail, variant: 'destructive' })
  }
}

const runSentimentTask = async (row) => {
  if (!confirm(`确定要立即执行情绪分析任务"${row.name}"吗？`)) return
  try {
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/execute/${row.id}`)
    if (response.data.success) { toast({ title: '任务已启动' }); loadSentimentTasks() }
    else toast({ title: '执行失败', variant: 'destructive' })
  } catch (error) {
    toast({ title: '执行失败', description: error.response?.data?.detail, variant: 'destructive' })
  }
}

const cancelSentimentTask = async (row) => {
  if (!confirm(`确定要取消情绪分析任务"${row.name}"吗？`)) return
  try {
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/cancel/${row.id}`)
    if (response.data.success) { toast({ title: '任务已取消' }); loadSentimentTasks() }
  } catch (error) {
    toast({ title: '取消失败', variant: 'destructive' })
  }
}

const toggleSentimentEnable = async (row) => {
  const action = row.enabled ? '禁用' : '启用'
  if (!confirm(`确定要${action}情绪分析任务"${row.name}"吗？`)) return
  try {
    const endpoint = row.enabled ? 'disable' : 'enable'
    const response = await axios.post(`${API_BASE}/api/sentiment-tasks/configs/${row.id}/${endpoint}`)
    if (response.data.success) { toast({ title: `任务已${action}` }); loadSentimentTasks() }
  } catch (error) {
    toast({ title: '操作失败', variant: 'destructive' })
  }
}

const resetSentimentForm = () => {
  Object.assign(sentimentForm, { id: null, name: '', description: '', time_range_hours: 24, batch_size: 20, cron_expression: '' })
}

const submitSentimentForm = async () => {
  if (!sentimentForm.name) { toast({ title: '请输入任务名称', variant: 'destructive' }); return }
  try {
    submitting.value = true
    const data = { name: sentimentForm.name, description: sentimentForm.description, time_range_hours: sentimentForm.time_range_hours, batch_size: sentimentForm.batch_size, cron_expression: sentimentForm.cron_expression || null, task_type: 'manual', enabled: true }
    if (isSentimentEdit.value) await axios.put(`${API_BASE}/api/sentiment-tasks/configs/${sentimentForm.id}`, data)
    else await axios.post(`${API_BASE}/api/sentiment-tasks/configs`, data)
    toast({ title: isSentimentEdit.value ? '保存成功' : '创建成功' })
    sentimentDialogVisible.value = false
    loadSentimentTasks()
  } catch (error) {
    toast({ title: '提交失败', description: error.response?.data?.detail, variant: 'destructive' })
  } finally {
    submitting.value = false
  }
}

const submitForm = async () => {
  if (!form.name) { toast({ title: '请输入任务名称', variant: 'destructive' }); return }
  submitting.value = true
  try {
    const submitData = { name: form.name, task_type: form.task_type, description: form.description, target_code: form.target_code, target_name: form.target_name, cron_expression: form.cron_expression || null, retry_times: form.retry_times, retry_interval: form.retry_interval, data_sources: form.data_sources }
    if (isEdit.value) await axios.put(`${API_BASE}/api/collector-tasks/${form.id}/update`, submitData)
    else await axios.post(`${API_BASE}/api/collector-tasks/create`, submitData)
    toast({ title: isEdit.value ? '任务已更新' : '任务已创建' })
    dialogVisible.value = false
    loadTasks()
  } catch (error) {
    toast({ title: '提交失败', description: error.response?.data?.detail, variant: 'destructive' })
  } finally {
    submitting.value = false
  }
}

const resetForm = () => {
  form.id = null; form.name = ''; form.task_type = 'stock'; form.description = ''
  form.target_code = ''; form.target_name = ''; form.cron_expression = ''
  form.retry_times = 3; form.retry_interval = 60; form.data_sources = ['eastmoney']
}

const runTask = async (row) => {
  if (!confirm(`确定要立即执行任务"${row.name}"吗？`)) return
  try {
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/run`)
    toast({ title: '任务已提交执行' }); loadTasks()
  } catch (error) {
    toast({ title: '执行失败', description: error.response?.data?.detail, variant: 'destructive' })
  }
}

const cancelTask = async (row) => {
  if (!confirm(`确定要取消任务"${row.name}"吗？`)) return
  try {
    await axios.post(`${API_BASE}/api/collector-tasks/${row.id}/cancel`)
    toast({ title: '任务已取消' }); loadTasks()
  } catch (error) {
    toast({ title: '取消失败', variant: 'destructive' })
  }
}

const toggleEnable = async (row) => {
  try {
    if (row.enabled && !confirm(`确定要禁用任务"${row.name}"吗？`)) return
    const url = row.enabled ? `${API_BASE}/api/collector-tasks/${row.id}/disable` : `${API_BASE}/api/collector-tasks/${row.id}/enable`
    await axios.post(url)
    toast({ title: row.enabled ? '任务已禁用' : '任务已启用' }); loadTasks()
  } catch (error) {
    toast({ title: '操作失败', variant: 'destructive' })
  }
}

const deleteTask = async (row) => {
  if (!confirm(`确定要删除任务"${row.name}"吗？`)) return
  try {
    await axios.delete(`${API_BASE}/api/collector-tasks/${row.id}/delete`)
    toast({ title: '任务已删除' }); loadTasks()
  } catch (error) {
    toast({ title: '删除失败', variant: 'destructive' })
  }
}

const getTypeLabel = (type) => ({ stock: '个股', sector: '板块', market: '市场', announcement: '公告' }[type] || type)
const getTypeVariant = (type) => ({ stock: 'default', sector: 'success', market: 'warning', announcement: 'destructive' }[type] || 'secondary')
const getStatusVariant = (row) => { if (!row.enabled) return 'secondary'; if (row.is_running) return 'success'; return 'warning' }
const getStatusLabel = (row) => { if (!row.enabled) return '已禁用'; if (row.is_running) return '运行中'; return '等待中' }
const formatDateTime = (isoString) => { if (!isoString) return '从未'; const d = new Date(isoString); return d.toLocaleString('zh-CN') }
const getSuccessRateColor = (rate) => { if (rate >= 90) return 'text-success'; if (rate >= 70) return 'text-warning'; return 'text-destructive' }

onMounted(() => {
  wsService.connect(API_BASE, 'collector-tasks-page')
  wsUnsubscribe = wsService.subscribe('tasks', (event) => {
    if (['task_updated', 'task_status_changed'].includes(event.eventType)) {
      loadTasks(); loadSentimentTasks()
    }
  })
  loadTasks(); loadSentimentTasks()
})

onUnmounted(() => {
  if (wsUnsubscribe) wsUnsubscribe()
  wsService.disconnect()
})
</script>
