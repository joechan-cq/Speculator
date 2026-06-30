<template>
  <div class="p-6 space-y-4">
    <!-- Header -->
    <div class="flex items-center gap-3">
      <h1 class="text-lg font-semibold">推荐选股</h1>
      <Badge variant="secondary">多因子评分</Badge>
    </div>

    <!-- Input form -->
    <Card>
      <div class="p-4">
        <div class="grid grid-cols-1 sm:grid-cols-4 gap-4 items-end">
          <div class="space-y-1.5">
            <Label>行业（可选）</Label>
            <select
              v-model="form.industry"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            >
              <option value="">全市场（不限行业）</option>
              <option v-for="ind in industries" :key="ind" :value="ind">{{ ind }}</option>
            </select>
          </div>
          <div class="space-y-1.5">
            <Label>过滤选项</Label>
            <div class="flex items-center gap-2 h-9">
              <input
                type="checkbox"
                id="exclude_kechuangban"
                v-model="form.exclude_kechuangban"
                class="w-4 h-4 rounded border-input"
              />
              <label for="exclude_kechuangban" class="text-sm cursor-pointer select-none">排除科创板（688）</label>
            </div>
          </div>
          <div class="sm:col-span-2 flex items-end gap-2">
            <Button @click="handleRecommend" :disabled="analyzing" class="flex-1" size="lg">
              <Sparkles class="w-4 h-4 mr-1" />
              {{ analyzing ? '分析中...' : '开始推荐' }}
            </Button>
            <Button v-if="analyzing" @click="handleStop" variant="outline" size="lg">停止</Button>
          </div>
        </div>
      </div>
    </Card>

    <!-- Results -->
    <div v-if="streamEvents.length > 0 || result" class="grid grid-cols-1 lg:grid-cols-5 gap-4">
      <!-- Left: process -->
      <div class="lg:col-span-2 space-y-2">
        <h2 class="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
          <Activity class="w-4 h-4" />
          分析过程
        </h2>
        <div ref="timeline" class="event-timeline overflow-y-auto max-h-[700px] space-y-2 pr-1">
          <div
            v-for="(event, index) in streamEvents"
            :key="index"
            :class="['rounded-md border p-3 text-sm', getEventCardClass(event.type)]"
          >
            <div class="flex items-center justify-between mb-1">
              <span class="font-medium text-xs">{{ getEventTitle(event) }}</span>
              <span class="text-xs text-muted-foreground">{{ event.time }}</span>
            </div>
            <div v-if="event.type === 'thinking'" class="text-muted-foreground text-xs">{{ event.message }}</div>
            <div v-if="event.type === 'tool_call'" class="text-xs">
              <div><strong>工具：</strong>{{ event.tool }}</div>
              <pre class="bg-muted/50 rounded p-2 overflow-x-auto text-xs max-h-24 mt-1">{{ formatPreview(JSON.stringify(event.arguments, null, 2)) }}</pre>
            </div>
            <div v-if="event.type === 'tool_result'" class="text-xs">
              <pre v-if="event.success" class="bg-muted/50 rounded p-2 overflow-x-auto max-h-24">{{ formatPreview(event.result) }}</pre>
              <div v-else class="text-red-500">{{ event.error }}</div>
            </div>
            <div v-if="event.type === 'thought'" class="text-xs text-muted-foreground">{{ formatPreview(event.content) }}</div>
            <div v-if="event.type === 'end'" class="text-xs text-green-600">完成 — 迭代: {{ event.iterations || 0 }} | 工具调用: {{ event.tools_used || 0 }}</div>
            <div v-if="event.type === 'error'" class="text-xs text-red-500">{{ event.message }}</div>
          </div>
        </div>
      </div>

      <!-- Right: recommendation report -->
      <div class="lg:col-span-3 space-y-2">
        <h2 class="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
          <Star class="w-4 h-4" />
          推荐结果
        </h2>
        <div v-if="result">
          <div class="p-2 bg-blue-50 dark:bg-blue-950 text-blue-700 dark:text-blue-300 rounded-md text-xs mb-2">
            AI 生成内容，仅供参考，不构成投资建议
          </div>
          <div
            class="report-text overflow-y-auto max-h-[750px] p-4 bg-muted/20 rounded-md border border-border markdown-content"
            v-html="formatReport(result)"
          />
        </div>
        <div v-else class="flex flex-col items-center justify-center py-16 text-muted-foreground">
          <Loader2 class="w-8 h-8 mb-2 animate-spin opacity-40" />
          <p class="text-sm">正在分析中，请稍候...</p>
        </div>
      </div>
    </div>

    <!-- Empty state -->
    <div v-if="!streamEvents.length && !result" class="flex flex-col items-center justify-center py-16 text-muted-foreground">
      <Sparkles class="w-16 h-16 mb-4 opacity-20" />
      <p>设置筛选条件后点击开始推荐</p>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, onMounted } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import { Sparkles, Activity, Star, Loader2 } from 'lucide-vue-next'
import { Button, Badge, Card, Label } from '@/components/ui'
import axios from 'axios'
import MarkdownIt from 'markdown-it'

const { toast } = useToast()
const md = new MarkdownIt({ html: true, linkify: true, typographer: true, breaks: true })
const API_BASE = '/api'

const form = reactive({ industry: '', exclude_kechuangban: false })
const industries = ref([])

onMounted(async () => {
  try {
    const res = await axios.get(`${API_BASE}/stock-recommend/industries`)
    if (res.data.code === 200) industries.value = res.data.data
  } catch (e) {
    console.error('获取行业列表失败', e)
  }
})
const analyzing = ref(false)
const result = ref(null)
const streamEvents = ref([])
const timeline = ref(null)
let abortController = null

const handleRecommend = async () => {
  analyzing.value = true
  result.value = null
  streamEvents.value = []
  abortController = new AbortController()
  await startStream()
}

const handleStop = () => {
  if (abortController) abortController.abort()
  analyzing.value = false
}

const startStream = async () => {
  try {
    const response = await fetch(`${API_BASE}/stock-recommend/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ industry: form.industry.trim(), exclude_kechuangban: form.exclude_kechuangban }),
      signal: abortController.signal,
    })
    if (!response.ok) throw new Error('请求失败')
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n'); buffer = lines.pop() || ''
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try { processEvent(JSON.parse(line.slice(6))) } catch (e) {}
        }
      }
    }
    toast({ title: '推荐完成' })
  } catch (error) {
    if (error.name !== 'AbortError') {
      toast({ title: '分析失败', description: error.message, variant: 'destructive' })
    }
  } finally {
    analyzing.value = false
  }
}

const processEvent = (event) => {
  streamEvents.value.push({ ...event, time: new Date().toLocaleTimeString() })
  if (event.type === 'end') result.value = event.content
  nextTick(() => {
    if (timeline.value) timeline.value.scrollTop = timeline.value.scrollHeight
  })
}

const formatPreview = (text, max = 300) => !text ? '' : text.length <= max ? text : text.slice(0, max) + '...'
const formatReport = (text) => !text ? '' : md.render(text)

const getEventTitle = (e) => ({ start: '开始分析', thinking: 'AI 思考', tool_call: '调用工具', tool_result: e.success ? '工具成功' : '工具失败', thought: 'AI 分析', end: '分析完成', error: '出现错误' }[e.type] || '事件')

const getEventCardClass = (type) => ({
  thinking: 'border-blue-200 bg-blue-50/50 dark:border-blue-800 dark:bg-blue-950/30',
  tool_call: 'border-yellow-200 bg-yellow-50/50 dark:border-yellow-800 dark:bg-yellow-950/30',
  tool_result: 'border-green-200 bg-green-50/50 dark:border-green-800 dark:bg-green-950/30',
  thought: 'border-gray-200 bg-gray-50/50 dark:border-gray-700 dark:bg-gray-900/30',
  end: 'border-green-300 bg-green-100/50 dark:border-green-700 dark:bg-green-900/30',
  error: 'border-red-200 bg-red-50/50 dark:border-red-800 dark:bg-red-950/30',
}[type] || 'border-border bg-card')
</script>

<style scoped>
.markdown-content :deep(h1), .markdown-content :deep(h2), .markdown-content :deep(h3) { font-weight: 600; margin-top: 1rem; margin-bottom: 0.5rem; }
.markdown-content :deep(h1) { font-size: 1.25rem; }
.markdown-content :deep(h2) { font-size: 1.1rem; border-bottom: 1px solid hsl(var(--border)); padding-bottom: 0.25rem; }
.markdown-content :deep(h3) { font-size: 1rem; }
.markdown-content :deep(p) { margin: 0.5rem 0; line-height: 1.7; }
.markdown-content :deep(ul), .markdown-content :deep(ol) { padding-left: 1.5rem; margin: 0.5rem 0; }
.markdown-content :deep(code) { background: hsl(var(--muted)); padding: 0.1em 0.4em; border-radius: 3px; font-size: 0.85em; }
.markdown-content :deep(table) { width: 100%; border-collapse: collapse; margin: 0.75rem 0; }
.markdown-content :deep(th), .markdown-content :deep(td) { border: 1px solid hsl(var(--border)); padding: 0.4rem 0.75rem; text-align: left; }
.markdown-content :deep(th) { background: hsl(var(--muted)); font-weight: 600; }
</style>
