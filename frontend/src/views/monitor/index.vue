<template>
  <div class="p-6 space-y-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">系统状态监控</h1>
        <p class="text-sm text-muted-foreground mt-0.5">实时监控各服务运行状态</p>
      </div>
      <Button @click="refreshAll" :loading="loading" variant="outline" size="sm">
        <RefreshCw class="w-3.5 h-3.5 mr-1.5" />刷新
      </Button>
    </div>

    <!-- Service status in one card, divided -->
    <Card>
      <div class="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-border">
        <!-- Redis -->
        <div class="p-4 flex items-center gap-3">
          <div :class="['w-2 h-2 rounded-full flex-shrink-0', redisStatus.status === 'running' ? 'bg-success shadow-[0_0_6px] shadow-success/50' : 'bg-destructive']" />
          <div class="min-w-0">
            <div class="text-xs text-muted-foreground">Redis</div>
            <div class="text-sm font-medium mt-0.5 truncate">{{ redisStatus.status === 'running' ? '运行中' : (redisStatus.status || '已停止') }}</div>
          </div>
          <div class="ml-auto text-xs text-muted-foreground flex-shrink-0" v-if="redisStatus.port">:{{ redisStatus.port }}</div>
        </div>

        <!-- API -->
        <div class="p-4 flex items-center gap-3">
          <div :class="['w-2 h-2 rounded-full flex-shrink-0', apiStatus.status === 'running' ? 'bg-success shadow-[0_0_6px] shadow-success/50' : 'bg-destructive']" />
          <div class="min-w-0 flex-1">
            <div class="text-xs text-muted-foreground">API 服务</div>
            <div class="text-sm font-medium mt-0.5">{{ apiStatus.status === 'running' ? '运行中' : (apiStatus.status || '已停止') }}</div>
          </div>
          <div v-if="apiStatus.status === 'running'" class="flex gap-1 ml-auto flex-shrink-0">
            <Button size="sm" variant="ghost" @click="controlService('api', 'restart')" :loading="controlling" class="h-6 px-2 text-xs text-muted-foreground hover:text-foreground">重启</Button>
          </div>
        </div>

        <!-- Celery -->
        <div class="p-4 flex items-center gap-3">
          <div :class="['w-2 h-2 rounded-full flex-shrink-0', celeryStatus.status === 'running' ? 'bg-success shadow-[0_0_6px] shadow-success/50' : 'bg-warning']" />
          <div class="min-w-0 flex-1">
            <div class="text-xs text-muted-foreground">Celery Worker</div>
            <div class="text-sm font-medium mt-0.5">{{ celeryStatus.status === 'running' ? '工作中' : (celeryStatus.status || '已停止') }}</div>
          </div>
          <div v-if="celeryStatus.status === 'running'" class="flex gap-1 ml-auto flex-shrink-0">
            <Button size="sm" variant="ghost" @click="controlService('celery', 'restart')" :loading="controlling" class="h-6 px-2 text-xs text-muted-foreground hover:text-foreground">重启</Button>
          </div>
        </div>

        <!-- MCP -->
        <div class="p-4 flex items-center gap-3">
          <div :class="['w-2 h-2 rounded-full flex-shrink-0', getMcpDotClass()]" />
          <div class="min-w-0 flex-1">
            <div class="text-xs text-muted-foreground">MCP Server</div>
            <div class="text-sm font-medium mt-0.5">{{ mcpStatus.running }}/{{ mcpStatus.total }} 运行中</div>
          </div>
          <Button size="sm" variant="ghost" @click="showMcpDetail" class="h-6 px-2 text-xs text-muted-foreground hover:text-foreground ml-auto flex-shrink-0">详情</Button>
        </div>
      </div>
    </Card>

    <!-- Start buttons — only shown if services are stopped -->
    <div class="flex gap-2" v-if="apiStatus.status === 'stopped' || celeryStatus.status === 'stopped'">
      <Button v-if="apiStatus.status === 'stopped'" size="sm" @click="controlService('api', 'start')" :loading="controlling">
        <PlayCircle class="w-3.5 h-3.5 mr-1" />启动 API
      </Button>
      <Button v-if="celeryStatus.status === 'stopped'" size="sm" variant="secondary" @click="controlService('celery', 'start')" :loading="controlling">
        <PlayCircle class="w-3.5 h-3.5 mr-1" />启动 Worker
      </Button>
    </div>

    <!-- Resources + Tasks in 2-col on large screens -->
    <div class="grid grid-cols-1 xl:grid-cols-3 gap-5">
      <!-- Resources -->
      <Card class="xl:col-span-1">
        <div class="p-4 border-b border-border">
          <h2 class="text-sm font-semibold">系统资源</h2>
        </div>
        <div class="p-4 space-y-4">
          <div class="space-y-1.5">
            <div class="flex justify-between text-xs">
              <span class="text-muted-foreground">CPU</span>
              <span class="font-medium tabular-nums">{{ cpuUsage }}%</span>
            </div>
            <Progress :value="cpuUsage" :color="cpuUsage > 80 ? 'destructive' : cpuUsage > 50 ? 'warning' : 'success'" />
          </div>
          <div class="space-y-1.5">
            <div class="flex justify-between text-xs">
              <span class="text-muted-foreground">内存</span>
              <span class="font-medium tabular-nums">{{ memoryUsage }} <span class="text-muted-foreground">/ {{ memoryTotal }} MB</span></span>
            </div>
            <Progress :value="memoryPercentage" :color="memoryPercentage > 80 ? 'destructive' : memoryPercentage > 50 ? 'warning' : 'success'" />
          </div>
          <div class="space-y-1.5">
            <div class="flex justify-between text-xs">
              <span class="text-muted-foreground">磁盘</span>
              <span class="font-medium tabular-nums">{{ diskUsage }}%</span>
            </div>
            <Progress :value="diskUsage" :color="diskUsage > 80 ? 'destructive' : diskUsage > 50 ? 'warning' : 'success'" />
          </div>
        </div>
      </Card>

      <!-- Tasks -->
      <Card class="xl:col-span-2">
        <div class="p-4 border-b border-border flex items-center justify-between">
          <h2 class="text-sm font-semibold">任务队列</h2>
          <Button size="sm" variant="ghost" @click="refreshTasks" :loading="tasksLoading" class="h-7 w-7 p-0">
            <RefreshCw class="w-3.5 h-3.5" />
          </Button>
        </div>

        <!-- 4 stat boxes -->
        <div class="grid grid-cols-4 divide-x divide-border border-b border-border">
          <div class="p-3 text-center">
            <div class="text-2xl font-bold tabular-nums">{{ taskStats.total_tasks || 0 }}</div>
            <div class="text-xs text-muted-foreground mt-0.5">总任务</div>
          </div>
          <div class="p-3 text-center">
            <div class="text-2xl font-bold tabular-nums text-success">{{ taskStats.running_tasks || 0 }}</div>
            <div class="text-xs text-muted-foreground mt-0.5">运行中</div>
          </div>
          <div class="p-3 text-center">
            <div class="text-2xl font-bold tabular-nums text-warning">{{ taskStats.pending_tasks || 0 }}</div>
            <div class="text-xs text-muted-foreground mt-0.5">待执行</div>
          </div>
          <div class="p-3 text-center">
            <div :class="['text-2xl font-bold tabular-nums', (taskStats.success_rate||0) >= 90 ? 'text-success' : (taskStats.success_rate||0) >= 70 ? 'text-warning' : 'text-destructive']">
              {{ taskStats.success_rate || 0 }}%
            </div>
            <div class="text-xs text-muted-foreground mt-0.5">成功率</div>
          </div>
        </div>

        <!-- Task table -->
        <div class="overflow-auto max-h-64">
          <table class="w-full text-sm">
            <thead class="sticky top-0 bg-card">
              <tr class="border-b border-border">
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">任务名称</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-30">状态</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-50">下次执行</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-32">Cron</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="task in taskList" :key="task.name" class="border-b border-border/50 hover:bg-muted/30 transition-colors">
                <td class="px-4 py-2.5 font-medium text-sm">{{ task.name }}</td>
                <td class="px-4 py-2.5">
                  <Badge :variant="getTaskStatusVariant(task.status)" class="text-xs">{{ getTaskStatusText(task.status) }}</Badge>
                </td>
                <td class="px-4 py-2.5 text-xs text-muted-foreground">
                  <template v-if="task.status === 'running' && task.start_time">
                    <span>开始: {{ formatDateTime(task.start_time) }}</span>
                  </template>
                  <template v-else-if="task.next_run">
                    {{ formatDateTime(task.next_run) }}<span class="text-primary ml-1.5">{{ formatCountdown(task.next_run) }}</span>
                  </template>
                  <template v-else>-</template>
                </td>
                <td class="px-4 py-2.5 text-xs font-mono text-muted-foreground">{{ task.cron_expression || '手动' }}</td>
              </tr>
              <tr v-if="!taskList.length">
                <td colspan="4" class="px-4 py-10 text-center text-sm text-muted-foreground">暂无任务数据</td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>
    </div>

    <!-- MCP Dialog -->
    <Dialog v-model="mcpDialogVisible">
      <DialogContent class="max-w-4xl">
        <DialogHeader>
          <DialogTitle>MCP Server 状态</DialogTitle>
        </DialogHeader>
        <div class="rounded-lg border border-border overflow-hidden">
          <table class="w-full text-sm">
            <thead class="bg-muted/50">
              <tr>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">名称</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-20">端口</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-20">PID</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground w-24">状态</th>
                <th class="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">启动命令</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in mcpServers" :key="s.name" class="border-t border-border hover:bg-muted/30 transition-colors">
                <td class="px-4 py-2.5 font-medium">{{ s.name }}</td>
                <td class="px-4 py-2.5 text-muted-foreground">{{ s.port }}</td>
                <td class="px-4 py-2.5 text-muted-foreground">{{ s.pid }}</td>
                <td class="px-4 py-2.5">
                  <Badge :variant="s.running ? 'success' : 'destructive'">{{ s.running ? '运行中' : '已停止' }}</Badge>
                </td>
                <td class="px-4 py-2.5 text-xs font-mono text-muted-foreground truncate max-w-xs">{{ s.command }}</td>
              </tr>
              <tr v-if="!mcpServers.length">
                <td colspan="5" class="px-4 py-8 text-center text-sm text-muted-foreground">暂无数据</td>
              </tr>
            </tbody>
          </table>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="mcpDialogVisible = false">关闭</Button>
          <Button @click="refreshMcpFromDialog" :loading="mcpRefreshing">
            <RefreshCw class="w-3.5 h-3.5 mr-1.5" />刷新
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import {
  RefreshCw, PlayCircle
} from 'lucide-vue-next'
import {
  Button, Badge, Card, Dialog, DialogContent, DialogHeader,
  DialogTitle, DialogFooter, Progress
} from '@/components/ui'
import axios from 'axios'
import wsService from '@/services/websocket'
import { getMcpServersStatus } from '@/api/mcp'

const { toast } = useToast()
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

let wsUnsubscribe = null
const loading = ref(false)
const controlling = ref(false)
const redisStatus = ref({ status: 'stopped' })
const apiStatus = ref({ status: 'stopped' })
const celeryStatus = ref({ status: 'stopped' })
const mcpStatus = ref({ enabled: true, running: 0, total: 0 })
const mcpServers = ref([])
const mcpDialogVisible = ref(false)
const mcpRefreshing = ref(false)

const getMcpDotClass = () => {
  if (!mcpStatus.value.enabled) return 'bg-muted-foreground'
  if (mcpStatus.value.running === mcpStatus.value.total && mcpStatus.value.total > 0) return 'bg-success shadow-[0_0_6px] shadow-success/50'
  if (mcpStatus.value.running > 0) return 'bg-warning shadow-[0_0_6px] shadow-warning/50'
  return 'bg-destructive'
}

const cpuUsage = ref(25.5)
const memoryUsage = ref(2048)
const memoryTotal = ref(8192)
const diskUsage = ref(45.2)

const memoryPercentage = computed(() => Math.round((memoryUsage.value / memoryTotal.value) * 100))

const taskList = ref([])
const taskStats = ref({ total_tasks: 0, running_tasks: 0, pending_tasks: 0, success_rate: 0 })
const tasksLoading = ref(false)

const getSystemStatus = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/system/status`)
    const services = response.data.services
    redisStatus.value = services.redis
    apiStatus.value = services.api
    celeryStatus.value = services.celery
  } catch (error) {
    console.error('获取系统状态失败:', error)
    redisStatus.value = { status: 'stopped' }
    apiStatus.value = { status: 'stopped' }
    celeryStatus.value = { status: 'stopped' }
  }
}

const getTaskList = async () => {
  try {
    const response = await axios.get(`${API_BASE}/api/tasks/list`)
    taskList.value = response.data
    const statsResponse = await axios.get(`${API_BASE}/api/tasks/stats/summary`)
    taskStats.value = statsResponse.data
  } catch (error) {
    console.error('获取任务列表失败:', error)
  }
}

const refreshTasks = async () => {
  tasksLoading.value = true
  try {
    await getTaskList()
    toast({ title: '任务列表已更新', variant: 'default' })
  } catch (error) {
    toast({ title: '刷新失败', description: error.message, variant: 'destructive' })
  } finally {
    tasksLoading.value = false
  }
}

const controlService = async (service, action) => {
  controlling.value = true
  try {
    const response = await axios.post(`${API_BASE}/api/system/control`, { action }, { params: { service } })
    if (response.data.success) {
      toast({ title: `操作成功`, description: response.data.message })
      await getSystemStatus()
    } else {
      toast({ title: '操作失败', description: response.data.message, variant: 'destructive' })
    }
  } catch (error) {
    toast({ title: '操作失败', description: error.message, variant: 'destructive' })
  } finally {
    controlling.value = false
  }
}

const refreshAll = async () => {
  loading.value = true
  try {
    await Promise.all([getSystemStatus(), getTaskList(), getMcpStatus()])
    toast({ title: '状态已更新' })
  } catch (error) {
    toast({ title: '刷新失败', description: error.message, variant: 'destructive' })
  } finally {
    loading.value = false
  }
}

const formatDateTime = (dateString) => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

const formatCountdown = (dateString) => {
  if (!dateString) return ''
  const target = new Date(dateString)
  const now = new Date()
  const diff = target - now
  if (diff <= 0) return '即将执行'
  const minutes = Math.floor(diff / 60000)
  const seconds = Math.floor((diff % 60000) / 1000)
  if (minutes > 60) {
    const hours = Math.floor(minutes / 60)
    return `${hours}小时${minutes % 60}分后`
  }
  return `${minutes}分${seconds}秒后`
}

const getTaskStatusVariant = (status) => {
  switch (status) {
    case 'success': return 'success'
    case 'failed': return 'destructive'
    case 'running': return 'warning'
    default: return 'secondary'
  }
}

const getTaskStatusText = (status) => {
  switch (status) {
    case 'success': return '成功'
    case 'failed': return '失败'
    case 'running': return '运行中'
    case 'pending': return '等待中'
    case 'stopped': return '已停止'
    default: return status
  }
}

const getMcpStatus = async () => {
  try {
    const res = await getMcpServersStatus()
    if (res.success) {
      mcpStatus.value = { enabled: res.enabled, running: res.running, total: res.total }
      mcpServers.value = res.servers || []
    }
  } catch (error) {
    console.error('获取 MCP 状态失败:', error)
  }
}

const refreshMcp = async () => {
  mcpRefreshing.value = true
  try {
    await getMcpStatus()
    toast({ title: 'MCP 状态已更新' })
  } finally {
    mcpRefreshing.value = false
  }
}

const showMcpDetail = () => {
  getMcpStatus()
  mcpDialogVisible.value = true
}

const refreshMcpFromDialog = async () => {
  await refreshMcp()
}

let updateInterval = null
onMounted(() => {
  wsService.connect(`${API_BASE}?t=${Date.now()}`, 'monitor-page')
  wsUnsubscribe = wsService.subscribe('tasks', (event) => {
    if (['task_updated', 'task_status_changed'].includes(event.eventType)) getTaskList()
  })
  wsService.subscribe('*', (event) => {
    if (event.eventType === 'connected') console.log('WS connected')
  })
  getSystemStatus()
  getTaskList()
  getMcpStatus()
  updateInterval = setInterval(() => {
    getSystemStatus()
    getTaskList()
    cpuUsage.value = Math.round((Math.random() * 40 + 20) * 10) / 10
    memoryUsage.value = Math.round(Math.random() * 2000 + 1500)
    diskUsage.value = Math.round((Math.random() * 20 + 40) * 10) / 10
  }, 5000)
})

onUnmounted(() => {
  if (updateInterval) clearInterval(updateInterval)
  if (wsUnsubscribe) wsUnsubscribe()
  wsService.disconnect()
})
</script>
