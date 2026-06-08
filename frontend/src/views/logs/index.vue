<template>
  <div class="p-5 space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">日志查看</h1>
        <p class="text-sm text-muted-foreground mt-0.5">系统运行日志与 Agent 会话记录</p>
      </div>
      <Button variant="outline" size="sm" @click="refreshLogs" :loading="loading">
        <RefreshCw class="w-3.5 h-3.5" />
      </Button>
    </div>

    <!-- Tabs -->
    <div class="flex gap-1 border-b border-border">
      <button
        v-for="tab in [{ key: 'system', label: '系统日志' }, { key: 'agent', label: 'Agent 日志' }]"
        :key="tab.key"
        :class="['px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px', activeTab === tab.key ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground']"
        @click="switchTab(tab.key)"
      >{{ tab.label }}</button>
    </div>

    <!-- Agent tab -->
    <div v-if="activeTab === 'agent'" class="space-y-4">
      <!-- Stats -->
      <div class="grid grid-cols-2 md:grid-cols-5 gap-4">
        <Card class="p-4 text-center">
          <div class="text-2xl font-bold tabular-nums">{{ agentStats.total_sessions }}</div>
          <div class="text-xs text-muted-foreground mt-1">总会话数</div>
        </Card>
        <Card class="p-4 text-center">
          <div class="text-2xl font-bold tabular-nums text-primary">{{ agentStats.total_tools_used }}</div>
          <div class="text-xs text-muted-foreground mt-1">总工具调用</div>
        </Card>
        <Card class="p-4 text-center">
          <div class="text-2xl font-bold tabular-nums text-warning">{{ agentStats.avg_iterations_per_session?.toFixed(2) }}</div>
          <div class="text-xs text-muted-foreground mt-1">平均迭代</div>
        </Card>
        <Card class="p-4 text-center">
          <div class="text-2xl font-bold tabular-nums text-success">{{ agentStats.success_rate?.toFixed(2) }}%</div>
          <div class="text-xs text-muted-foreground mt-1">成功率</div>
        </Card>
        <Card class="p-4 text-center">
          <div class="text-2xl font-bold tabular-nums text-purple-500">{{ (agentStats.total_tokens || 0).toLocaleString() }}</div>
          <div class="text-xs text-muted-foreground mt-1">累计 Token</div>
        </Card>
      </div>

      <!-- Date filter -->
      <div class="flex items-center gap-2">
        <Label class="text-sm">日期</Label>
        <Input v-model="selectedDate" type="date" class="w-48" @change="loadAgentSessions" />
      </div>

      <!-- Sessions table -->
      <div class="overflow-auto rounded-md border border-border">
        <table class="w-full text-sm">
          <thead class="bg-muted/50">
            <tr>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground w-44">会话 ID</th>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground w-40">开始时间</th>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground">用户输入</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-20">迭代</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-20">工具</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-28">Token 消耗</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-20">状态</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-20">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in agentSessions" :key="row.session_id" class="border-t border-border hover:bg-muted/30">
              <td class="px-3 py-2 text-xs font-mono">{{ row.session_id }}</td>
              <td class="px-3 py-2 text-xs text-muted-foreground">{{ row.start_time }}</td>
              <td class="px-3 py-2 text-xs truncate max-w-[260px]" :title="row.input">{{ row.input }}</td>
              <td class="px-3 py-2 text-xs text-center">{{ row.iterations }}</td>
              <td class="px-3 py-2 text-xs text-center">{{ row.tools_used }}</td>
              <td class="px-3 py-2 text-xs text-center tabular-nums">{{ (row.total_tokens || 0).toLocaleString() }}</td>
              <td class="px-3 py-2 text-center">
                <Badge :variant="row.has_error ? 'destructive' : 'success'" class="text-xs">{{ row.has_error ? '有错误' : '成功' }}</Badge>
              </td>
              <td class="px-3 py-2 text-center">
                <Button size="sm" variant="outline" @click="viewAgentDetail(row)">查看详情</Button>
              </td>
            </tr>
            <tr v-if="agentSessions.length === 0">
              <td colspan="8" class="py-10 text-center text-muted-foreground text-sm">暂无数据</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- System logs tab -->
    <div v-if="activeTab === 'system'" class="space-y-4">
      <!-- Filters -->
      <div class="flex flex-wrap gap-3 p-3 bg-muted/30 rounded-md">
        <div class="space-y-1">
          <Label class="text-xs">模块</Label>
          <Select v-model="selectedModule" class="w-40" @change="onModuleChange">
            <option v-for="mod in modules" :key="mod" :value="mod">{{ getModuleLabel(mod) }}</option>
          </Select>
        </div>
        <div class="space-y-1">
          <Label class="text-xs">日期</Label>
          <Select v-model="selectedDate" class="w-40" @change="loadLogs">
            <option v-for="date in logDates" :key="date" :value="date">{{ date }}</option>
          </Select>
        </div>
        <div class="space-y-1">
          <Label class="text-xs">级别</Label>
          <Select v-model="selectedLevel" class="w-28" @change="loadLogs">
            <option value="">全部级别</option>
            <option value="DEBUG">DEBUG</option>
            <option value="INFO">INFO</option>
            <option value="WARNING">WARNING</option>
            <option value="ERROR">ERROR</option>
            <option value="CRITICAL">CRITICAL</option>
          </Select>
        </div>
        <div class="space-y-1">
          <Label class="text-xs">关键词</Label>
          <div class="flex gap-1">
            <Input v-model="keyword" placeholder="搜索关键词" class="w-48" @keyup.enter="loadLogs" />
            <Button size="sm" @click="loadLogs">
              <Search class="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>

      <!-- Log stats -->
      <div v-if="logContent.total_lines > 0" class="flex gap-2 flex-wrap">
        <Badge variant="secondary">总行数：{{ logContent.total_lines }}</Badge>
        <Badge v-if="logContent.level_counts.INFO" variant="default">INFO：{{ logContent.level_counts.INFO }}</Badge>
        <Badge v-if="logContent.level_counts.WARNING" variant="warning">WARNING：{{ logContent.level_counts.WARNING }}</Badge>
        <Badge v-if="logContent.level_counts.ERROR" variant="destructive">ERROR：{{ logContent.level_counts.ERROR }}</Badge>
        <Badge v-if="logContent.level_counts.CRITICAL" variant="destructive">CRITICAL：{{ logContent.level_counts.CRITICAL }}</Badge>
      </div>

      <!-- Log content -->
      <div class="rounded-md border border-border bg-[#1e1e1e] overflow-hidden">
        <div class="h-[600px] overflow-y-auto font-mono text-[13px] leading-relaxed p-3 scroll-smooth" ref="logContentRef">
          <div v-if="logLines.length === 0" class="flex items-center justify-center h-full text-[#858585]">
            <span>暂无日志数据</span>
          </div>
          <div v-else>
            <div
              v-for="(line, index) in logLines"
              :key="index"
              class="flex py-0.5 border-b border-[#2d2d2d] last:border-0"
            >
              <span class="text-[#858585] min-w-[50px] text-right pr-4 select-none flex-shrink-0">{{ offset + index + 1 }}</span>
              <span :class="getLineTextClass(line)" class="flex-1 break-all whitespace-pre-wrap">{{ line }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Pagination -->
      <div v-if="logContent.has_more || offset > 0" class="flex justify-center items-center gap-2">
        <Button size="sm" variant="outline" :disabled="currentPage <= 1" @click="onPageChange(currentPage - 1)">上一页</Button>
        <span class="text-xs text-muted-foreground">第 {{ currentPage }} 页</span>
        <Button size="sm" variant="outline" :disabled="!logContent.has_more" @click="onPageChange(currentPage + 1)">下一页</Button>
      </div>

      <!-- Actions -->
      <div class="flex gap-3 justify-end">
        <Button variant="destructive" @click="showClearDialog = true" :disabled="!selectedModule">
          <Trash2 class="w-4 h-4 mr-1" />
          清理日志
        </Button>
        <Button variant="outline" @click="exportLogs" :disabled="logLines.length === 0">
          <Download class="w-4 h-4 mr-1" />
          导出日志
        </Button>
      </div>
    </div>

    <!-- Agent detail dialog -->
    <Dialog v-model="agentDetailVisible">
      <DialogContent class="max-w-4xl">
        <DialogHeader>
          <DialogTitle>Agent 会话详情</DialogTitle>
        </DialogHeader>
        <div v-if="currentAgentDetail" class="overflow-y-auto max-h-[calc(90vh-10rem)] space-y-4 pr-1">
          <!-- Basic info -->
          <div class="grid grid-cols-2 md:grid-cols-4 gap-3 p-3 bg-muted/20 rounded-md text-sm">
            <div><span class="font-medium text-muted-foreground">会话 ID：</span><span class="font-mono text-xs">{{ currentAgentDetail.session_id }}</span></div>
            <div><span class="font-medium text-muted-foreground">迭代次数：</span>{{ currentAgentDetail.iterations }}</div>
            <div class="flex items-center gap-2">
              <span class="font-medium text-muted-foreground">状态：</span>
              <Badge :variant="currentAgentDetail.has_error ? 'destructive' : 'success'" class="text-xs">{{ currentAgentDetail.has_error ? '有错误' : '成功' }}</Badge>
            </div>
            <div><span class="font-medium text-muted-foreground">Agent：</span>{{ currentAgentDetail.agent_name || '-' }}</div>
            <!-- Token stats -->
            <div><span class="font-medium text-muted-foreground">输入 Token：</span>{{ (currentAgentDetail.prompt_tokens || 0).toLocaleString() }}</div>
            <div><span class="font-medium text-muted-foreground">输出 Token：</span>{{ (currentAgentDetail.completion_tokens || 0).toLocaleString() }}</div>
            <div class="col-span-2"><span class="font-medium text-muted-foreground">总 Token：</span><span class="font-bold">{{ (currentAgentDetail.total_tokens || 0).toLocaleString() }}</span></div>
            <div class="col-span-4"><span class="font-medium text-muted-foreground">用户输入：</span>{{ currentAgentDetail.user_input }}</div>
            <div class="col-span-4">
              <div class="font-medium text-muted-foreground mb-1">AI 最终响应：</div>
              <div class="bg-muted/30 p-3 rounded text-sm whitespace-pre-wrap">{{ currentAgentDetail.ai_response || '无' }}</div>
            </div>
          </div>

          <!-- Events timeline -->
          <div v-if="currentAgentDetail.events && currentAgentDetail.events.length > 0">
            <h3 class="font-semibold mb-3">思考过程</h3>
            <div class="space-y-2">
              <div v-for="(ev, idx) in currentAgentDetail.events" :key="idx"
                   :class="['p-2.5 rounded-md border text-xs', eventClass(ev.event_type)]">
                <div class="flex items-center gap-2 mb-1 text-muted-foreground">
                  <span class="font-semibold uppercase tracking-wide">{{ eventLabel(ev.event_type) }}</span>
                  <span v-if="ev.iteration != null">轮次 {{ ev.iteration }}</span>
                  <span class="ml-auto font-mono text-[11px]">{{ ev.created_at }}</span>
                </div>
                <div class="whitespace-pre-wrap break-all leading-relaxed">{{ formatEventContent(ev) }}</div>
              </div>
            </div>
          </div>

          <!-- Tool calls summary (kept for quick scan) -->
          <div v-if="currentAgentDetail.tool_calls && currentAgentDetail.tool_calls.length > 0">
            <h3 class="font-semibold mb-3">工具调用汇总</h3>
            <div class="space-y-2">
              <div v-for="(call, index) in currentAgentDetail.tool_calls" :key="index" class="p-3 border border-border rounded-md bg-muted/10">
                <div class="flex items-center gap-2 mb-1.5">
                  <div class="w-5 h-5 rounded-full bg-primary/10 text-primary text-xs flex items-center justify-center font-semibold">{{ index + 1 }}</div>
                  <span class="text-xs font-medium">{{ call.tool }}</span>
                  <span class="text-xs text-muted-foreground ml-auto">{{ call.timestamp }}</span>
                </div>
                <div class="text-xs text-muted-foreground"><strong>参数：</strong><code class="bg-muted px-1 rounded">{{ call.arguments }}</code></div>
                <div v-if="call.result" class="text-xs mt-1 text-muted-foreground truncate" :title="call.result"><strong>结果：</strong>{{ call.result }}</div>
              </div>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="agentDetailVisible = false">关闭</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>

    <!-- Clear dialog -->
    <Dialog v-model="showClearDialog">
      <DialogContent class="max-w-sm">
        <DialogHeader>
          <DialogTitle>清理日志</DialogTitle>
        </DialogHeader>
        <div class="space-y-3 py-2">
          <Label>清理范围</Label>
          <div class="space-y-2">
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="clearScope" value="date" class="accent-primary" />
              <span class="text-sm">仅清理选中日期</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input type="radio" v-model="clearScope" value="module" class="accent-primary" />
              <span class="text-sm">清理该模块所有日志</span>
            </label>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="showClearDialog = false">取消</Button>
          <Button variant="destructive" @click="clearLogs" :loading="clearing">确认清理</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { RefreshCw, Search, Trash2, Download } from 'lucide-vue-next'
import { Button, Badge, Card, Input, Label, Select, Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import axios from 'axios'

const { toast } = useToast()
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

const activeTab = ref('system')
const loading = ref(false)
const clearing = ref(false)
const showClearDialog = ref(false)
const clearScope = ref('date')

// Agent logs
const agentSessions = ref([])
const agentStats = ref({ total_sessions: 0, total_tools_used: 0, avg_iterations_per_session: 0, success_rate: 0 })
const agentDetailVisible = ref(false)
const currentAgentDetail = ref(null)

// System logs
const modules = ref([])
const selectedModule = ref('')
const logDates = ref([])
const selectedDate = ref('')
const selectedLevel = ref('')
const keyword = ref('')
const logContent = ref({ total_lines: 0, level_counts: {}, lines: [], has_more: false })
const offset = ref(0)
const pageSize = 500
const currentPage = ref(1)
const logContentRef = ref(null)
const logLines = computed(() => logContent.value.lines || [])

const moduleLabels = {
  agent: 'Agent', collector: '新闻采集', sentiment: '情绪分析', market_data: '行情数据', storage: '数据存储',
  mobile_control: '移动端控制', system: '系统', predictor: '预测模块',
  services: '服务层', daily_report: '日报生成', daily_report_task: '日报任务'
}
function getModuleLabel(mod) { return moduleLabels[mod] || mod }

async function switchTab(tab) {
  activeTab.value = tab
  if (tab === 'agent') {
    await loadAgentSessions()
    await loadAgentStats()
  } else {
    await loadModules()
  }
}

async function loadAgentSessions() {
  loading.value = true
  try {
    const params = {}
    if (selectedDate.value) params.date = selectedDate.value
    const res = await axios.get(`${API_BASE}/api/agent-logs/sessions`, { params })
    agentSessions.value = res.data
  } catch (error) {
    toast({ title: '加载 Agent 会话列表失败', variant: 'destructive' })
  } finally { loading.value = false }
}

async function loadAgentStats() {
  try {
    const res = await axios.get(`${API_BASE}/api/agent-logs/stats`)
    agentStats.value = res.data
  } catch {}
}

async function viewAgentDetail(row) {
  try {
    const res = await axios.get(`${API_BASE}/api/agent-logs/sessions/${row.session_id}`)
    currentAgentDetail.value = res.data
    agentDetailVisible.value = true
  } catch {
    toast({ title: '加载 Agent 会话详情失败', variant: 'destructive' })
  }
}

async function loadModules() {
  try {
    const res = await axios.get(`${API_BASE}/api/logs/modules`)
    modules.value = res.data || []
    if (modules.value.length > 0 && !selectedModule.value) {
      selectedModule.value = modules.value[0]
      await loadLogDates()
    }
  } catch { toast({ title: '加载模块列表失败', variant: 'destructive' }) }
}

async function loadLogDates() {
  if (!selectedModule.value) return
  try {
    const res = await axios.get(`${API_BASE}/api/logs/modules/${selectedModule.value}/dates`)
    logDates.value = res.data || []
    if (logDates.value.length > 0 && !selectedDate.value) {
      selectedDate.value = logDates.value[0]
      await loadLogs()
    }
  } catch { toast({ title: '加载日期列表失败', variant: 'destructive' }) }
}

async function loadLogs() {
  if (!selectedModule.value) return
  loading.value = true
  offset.value = (currentPage.value - 1) * pageSize
  try {
    const params = { module: selectedModule.value, lines: pageSize, offset: offset.value }
    if (selectedDate.value) params.date = selectedDate.value
    if (selectedLevel.value) params.level = selectedLevel.value
    if (keyword.value) params.keyword = keyword.value
    const res = await axios.get(`${API_BASE}/api/logs/content`, { params })
    logContent.value = res.data
  } catch (e) {
    const detail = e.response?.data?.detail || ''
    if (!detail.includes('日志文件不存在') && !detail.includes('模块日志目录不存在')) {
      toast({ title: detail || '加载日志失败', variant: 'destructive' })
    }
    logContent.value = { total_lines: 0, level_counts: {}, lines: [], has_more: false }
  } finally { loading.value = false }
}

function onModuleChange() {
  selectedDate.value = ''
  selectedLevel.value = ''
  keyword.value = ''
  currentPage.value = 1
  loadLogDates()
}

function onPageChange(page) { currentPage.value = page; loadLogs() }
function refreshLogs() { currentPage.value = 1; loadLogs() }

async function clearLogs() {
  clearing.value = true
  try {
    const params = { module: selectedModule.value }
    if (clearScope.value === 'date' && selectedDate.value) params.date = selectedDate.value
    await axios.post(`${API_BASE}/api/logs/clear`, null, { params })
    toast({ title: '日志清理成功' })
    showClearDialog.value = false
    await loadLogDates()
    selectedDate.value = logDates.value.length > 0 ? logDates.value[0] : ''
    await loadLogs()
  } catch (e) {
    toast({ title: e.response?.data?.detail || '清理日志失败', variant: 'destructive' })
  } finally { clearing.value = false }
}

function exportLogs() {
  if (logLines.value.length === 0) return
  const blob = new Blob([logLines.value.join('\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${selectedModule.value}_${selectedDate.value || 'latest'}.log`
  a.click()
  URL.revokeObjectURL(url)
  toast({ title: '日志导出成功' })
}

function getLineTextClass(line) {
  if (line.includes('[ERROR]') || line.includes('[CRITICAL]')) return 'text-[#f48771]'
  if (line.includes('[WARNING]')) return 'text-[#dcdcaa]'
  return 'text-[#d4d4d4]'
}

function getDetailLogLevelClass(level) {
  const map = { INFO: 'text-[#4ec9b0]', ERROR: 'text-[#f44747]', WARNING: 'text-[#dcdcaa]', DEBUG: 'text-[#9cdcfe]', CRITICAL: 'text-[#f44747]' }
  return map[level] || 'text-[#d4d4d4]'
}

function eventLabel(type) {
  return { user_input: '用户输入', tool_call: '调用工具', tool_result: '工具结果', ai_response: 'AI 响应', error: '错误' }[type] || type
}

function eventClass(type) {
  return {
    user_input: 'border-blue-500/30 bg-blue-500/5',
    tool_call: 'border-orange-500/30 bg-orange-500/5',
    tool_result: 'border-green-500/30 bg-green-500/5',
    ai_response: 'border-purple-500/30 bg-purple-500/5',
    error: 'border-red-500/30 bg-red-500/5',
  }[type] || 'border-border bg-muted/10'
}

function formatEventContent(ev) {
  if (!ev.content) return ''
  if (ev.event_type === 'tool_call' || ev.event_type === 'tool_result') {
    try {
      const obj = JSON.parse(ev.content)
      return JSON.stringify(obj, null, 2)
    } catch { /* fallthrough */ }
  }
  return ev.content
}

onMounted(() => {
  if (activeTab.value === 'agent') { loadAgentSessions(); loadAgentStats() }
  else loadModules()
})
</script>
