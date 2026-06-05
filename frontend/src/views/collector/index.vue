<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">采集服务监控</h1>
        <p class="text-sm text-muted-foreground mt-0.5">新闻采集服务实时状态</p>
      </div>
      <Badge :variant="status.is_running ? 'success' : 'secondary'" class="px-2.5 py-1">
        <span :class="['w-1.5 h-1.5 rounded-full mr-1.5 inline-block', status.is_running ? 'bg-success' : 'bg-muted-foreground']" />
        {{ status.is_running ? '自动运行中' : '未运行' }}
      </Badge>
    </div>

    <!-- Stats -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
      <Card class="p-4 text-center">
        <div class="text-2xl font-bold tabular-nums">{{ status.enabled_tasks_count }}</div>
        <div class="text-xs text-muted-foreground mt-1">启用任务数</div>
      </Card>
      <Card class="p-4 text-center">
        <div class="text-2xl font-bold tabular-nums text-success">{{ status.running_tasks_count }}</div>
        <div class="text-xs text-muted-foreground mt-1">运行中任务</div>
      </Card>
      <Card class="p-4 text-center">
        <div class="text-2xl font-bold tabular-nums text-primary">{{ status.total_runs }}</div>
        <div class="text-xs text-muted-foreground mt-1">采集次数</div>
      </Card>
      <Card class="p-4 text-center">
        <div class="text-2xl font-bold tabular-nums text-warning">{{ status.total_collected }}</div>
        <div class="text-xs text-muted-foreground mt-1">采集新闻数</div>
      </Card>
    </div>

    <!-- Controls -->
    <div class="flex gap-3">
      <Button @click="handleCollectNow" :loading="collecting">
        <FileText class="w-4 h-4 mr-1" />
        {{ collecting ? '采集中...' : '立即采集' }}
      </Button>
      <Button variant="outline" @click="$router.push('/collector-tasks')">
        <Settings class="w-4 h-4 mr-1" />
        管理采集任务
      </Button>
    </div>

    <!-- Recent Tasks -->
    <div class="space-y-2">
      <h2 class="text-sm font-semibold flex items-center gap-2">
        <List class="w-4 h-4" />
        最近采集记录
      </h2>
      <div v-if="recentTasks.length === 0" class="text-center py-8 text-muted-foreground">暂无采集记录</div>
      <div v-else class="space-y-2">
        <Card v-for="task in recentTasks" :key="task.task_id" class="p-3">
          <div class="flex items-center justify-between">
            <div>
              <span class="font-medium text-sm">{{ task.task_name || task.task_id.substring(0, 8) + '...' }}</span>
              <div v-if="task.news_count" class="text-xs text-muted-foreground mt-0.5">采集新闻：{{ task.news_count }} 条</div>
              <div v-if="task.error" class="text-xs text-destructive mt-0.5">错误：{{ task.error }}</div>
            </div>
            <div class="flex items-center gap-2">
              <Badge :variant="getTaskVariant(task.status)">{{ getTaskStatusText(task.status) }}</Badge>
              <span class="text-xs text-muted-foreground">{{ task.updated_at }}</span>
            </div>
          </div>
        </Card>
      </div>
    </div>

    <!-- Running Tasks -->
    <div v-if="runningTasks.length > 0" class="space-y-2">
      <h2 class="text-sm font-semibold flex items-center gap-2">
        <Play class="w-4 h-4 text-success" />
        运行中任务
      </h2>
      <div class="rounded-md border border-border overflow-hidden">
        <table class="w-full text-sm">
          <thead class="bg-muted/50">
            <tr>
              <th class="px-4 py-2 text-left font-medium text-muted-foreground">任务名称</th>
              <th class="px-4 py-2 text-left font-medium text-muted-foreground w-20">类型</th>
              <th class="px-4 py-2 text-left font-medium text-muted-foreground">目标</th>
              <th class="px-4 py-2 text-left font-medium text-muted-foreground w-36">开始时间</th>
              <th class="px-4 py-2 text-left font-medium text-muted-foreground w-24">运行时长</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in runningTasks" :key="row.id" class="border-t border-border hover:bg-muted/30">
              <td class="px-4 py-2 font-medium">{{ row.name }}</td>
              <td class="px-4 py-2"><Badge :variant="getTypeVariant(row.task_type)">{{ getTypeLabel(row.task_type) }}</Badge></td>
              <td class="px-4 py-2 text-muted-foreground">{{ row.target_name }}</td>
              <td class="px-4 py-2 text-xs text-muted-foreground">{{ formatDateTime(row.start_time) }}</td>
              <td class="px-4 py-2 text-xs text-muted-foreground">{{ formatRunningTime(row.start_time) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import { FileText, Settings, List, Play } from 'lucide-vue-next'
import { Button, Badge, Card } from '@/components/ui'
import axios from 'axios'

const { toast } = useToast()
const router = { push: (path) => { window.location.href = path } }

const status = reactive({ is_running: false, enabled_tasks_count: 0, running_tasks_count: 0, total_tasks_count: 0, total_runs: 0, total_collected: 0, success_rate: 0, last_run: null })
const recentTasks = ref([])
const runningTasks = ref([])
const collecting = ref(false)

const loadStatus = async () => {
  try { const res = await axios.get('/api/collector/status'); Object.assign(status, res.data) } catch (e) {}
}
const loadRecentTasks = async () => {
  try { const res = await axios.get('/api/collector-tasks/recent'); recentTasks.value = res.data.tasks || [] } catch (e) {}
}
const loadRunningTasks = async () => {
  try {
    const res = await axios.get('/api/tasks/list')
    runningTasks.value = (res.data.tasks || []).filter(t => t.is_running)
  } catch (e) {}
}

const handleCollectNow = async () => {
  collecting.value = true
  try {
    const res = await axios.post('/api/collector/collect-now')
    toast({ title: res.data.message || '采集完成' })
    await loadStatus(); await loadRecentTasks()
  } catch (error) {
    toast({ title: '采集失败', variant: 'destructive' })
  } finally { collecting.value = false }
}

const getTaskStatusText = (s) => ({ pending: '等待中', running: '运行中', success: '成功', failed: '失败' }[s] || s)
const getTaskVariant = (s) => ({ pending: 'secondary', running: 'warning', success: 'success', failed: 'destructive' }[s] || 'secondary')
const getTypeVariant = (t) => ({ stock: 'default', sector: 'warning', market: 'success' }[t] || 'secondary')
const getTypeLabel = (t) => ({ stock: '个股', sector: '板块', market: '市场' }[t] || t)
const formatDateTime = (dt) => { if (!dt) return '-'; return new Date(dt).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }
const formatRunningTime = (startTime) => {
  if (!startTime) return '-'
  const diff = Math.floor((Date.now() - new Date(startTime)) / 1000)
  if (diff < 60) return `${diff}秒`
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟`
  return `${Math.floor(diff / 3600)}小时${Math.floor((diff % 3600) / 60)}分钟`
}

let refreshInterval = null
onMounted(() => {
  loadStatus(); loadRecentTasks(); loadRunningTasks()
  refreshInterval = setInterval(() => { loadStatus(); loadRunningTasks() }, 10000)
})
onUnmounted(() => { if (refreshInterval) clearInterval(refreshInterval) })
</script>
