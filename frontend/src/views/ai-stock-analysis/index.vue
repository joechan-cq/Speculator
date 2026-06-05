<template>
  <div class="p-6 space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-3">
        <h1 class="text-lg font-semibold">AI 股票分析师</h1>
        <Badge :variant="agentStatus.llm_configured ? 'success' : 'warning'">
          {{ agentStatus.llm_configured ? 'AI 已就绪' : '未配置 AI' }}
        </Badge>
      </div>
      <a href="/settings" class="text-sm text-primary hover:underline flex items-center gap-1">
        <Settings class="w-4 h-4" />
        前往配置 AI
      </a>
    </div>

    <!-- Input form -->
    <Card>
      <div class="p-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="space-y-1.5">
            <Label>股票代码</Label>
            <Input v-model="form.symbol" placeholder="如：600519" @keyup.enter="handleAnalyze" />
          </div>
          <div class="space-y-1.5">
            <Label>分析类型</Label>
            <Select v-model="form.analysis_type" class="w-full">
              <option value="ai">AI 智能分析</option>
              <option value="full">完整分析</option>
              <option value="kline">K 线分析</option>
              <option value="basic">基础分析</option>
            </Select>
          </div>
          <div class="space-y-1.5">
            <Label>K 线天数</Label>
            <input type="number" v-model.number="form.days" min="1" max="365" class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>
          <div class="flex items-end">
            <Button @click="handleAnalyze" :loading="analyzing" class="w-full" size="lg">
              <FileText class="w-4 h-4 mr-1" />
              {{ analyzing ? '分析中...' : '开始分析' }}
            </Button>
          </div>
        </div>
      </div>
    </Card>

    <!-- Results: two column layout -->
    <div v-if="streamEvents.length > 0 || analysisResult" class="grid grid-cols-1 lg:grid-cols-5 gap-4">
      <!-- Left: AI thinking process -->
      <div class="lg:col-span-2 space-y-2">
        <h2 class="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
          <Video class="w-4 h-4" />
          AI 思考过程
        </h2>
        <div class="event-timeline overflow-y-auto max-h-[700px] space-y-2 pr-1">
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
            <div v-if="event.type === 'tool_call'" class="space-y-1 text-xs">
              <div><strong>工具：</strong>{{ event.tool }}</div>
              <pre class="bg-muted/50 rounded p-2 overflow-x-auto text-xs max-h-32">{{ formatPreview(JSON.stringify(event.arguments, null, 2)) }}</pre>
              <Button v-if="JSON.stringify(event.arguments).length > 100" size="sm" variant="outline" @click="showDetail('tool-args', JSON.stringify(event.arguments, null, 2), '工具调用参数')" class="h-6 text-xs">查看详情</Button>
            </div>
            <div v-if="event.type === 'tool_result'" class="text-xs">
              <div :class="['font-medium mb-1', event.success ? 'text-green-600' : 'text-red-600']">{{ event.success ? '工具执行成功' : '工具执行失败' }}</div>
              <pre v-if="event.success" class="bg-muted/50 rounded p-2 overflow-x-auto max-h-32">{{ formatPreview(event.result) }}</pre>
              <div v-else class="text-red-500">{{ event.error }}</div>
              <Button v-if="event.success && event.result && event.result.length > 200" size="sm" variant="outline" @click="showDetail('tool-result', event.result, '工具执行结果')" class="h-6 text-xs mt-1">查看详情</Button>
            </div>
            <div v-if="event.type === 'thought'" class="text-xs text-muted-foreground">
              <p>{{ formatPreview(event.content) }}</p>
              <Button v-if="event.content && event.content.length > 300" size="sm" variant="outline" @click="showDetail('thought', event.content, 'AI 思考内容')" class="h-6 text-xs mt-1">查看详情</Button>
            </div>
            <div v-if="event.type === 'end'" class="text-xs text-green-600">
              <div>分析完成 — 迭代: {{ event.metadata?.iterations || 0 }} | 工具调用: {{ event.metadata?.tool_calls || 0 }}</div>
            </div>
            <div v-if="event.type === 'error'" class="text-xs text-red-500">{{ event.message }}</div>
          </div>
        </div>
      </div>

      <!-- Right: Analysis report -->
      <div class="lg:col-span-3 space-y-2">
        <h2 class="font-semibold text-sm flex items-center gap-2 text-muted-foreground">
          <FileText class="w-4 h-4" />
          AI 分析报告
        </h2>
        <div v-if="analysisResult?.data?.ai_generated" class="space-y-2">
          <div class="p-2 bg-blue-50 dark:bg-blue-950 text-blue-700 dark:text-blue-300 rounded-md text-xs">AI 生成内容，仅供参考，不构成投资建议</div>
          <div class="report-text overflow-y-auto max-h-[750px] p-4 bg-muted/20 rounded-md border border-border markdown-content" v-html="formatReport(analysisResult.data?.report || analysisResult.report)" />
        </div>
        <div v-else-if="analysisResult">
          <div class="report-text overflow-y-auto max-h-[750px] p-4 bg-muted/20 rounded-md border border-border markdown-content" v-html="formatReport(analysisResult.report)" />
        </div>
        <div v-else class="flex flex-col items-center justify-center py-16 text-muted-foreground">
          <Loader2 class="w-8 h-8 mb-2 animate-spin opacity-40" />
          <p class="text-sm">分析中，请稍候...</p>
        </div>
      </div>
    </div>

    <div v-if="!streamEvents.length && !analysisResult" class="flex flex-col items-center justify-center py-16 text-muted-foreground">
      <BrainCircuit class="w-16 h-16 mb-4 opacity-20" />
      <p>请输入股票代码开始分析</p>
    </div>

    <!-- Detail Dialog -->
    <Dialog v-model="detailDialog.visible">
      <DialogContent class="max-w-3xl max-h-[85vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>{{ detailDialog.title }}</DialogTitle>
        </DialogHeader>
        <div class="overflow-y-auto flex-1">
          <pre v-if="detailDialog.type === 'code'" class="bg-muted p-4 rounded text-xs overflow-x-auto whitespace-pre-wrap">{{ detailDialog.content }}</pre>
          <div v-else class="markdown-content" v-html="formatReport(detailDialog.content)" />
        </div>
        <DialogFooter>
          <Button variant="outline" @click="detailDialog.visible = false">关闭</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import { Settings, FileText, Video, BrainCircuit, Loader2 } from 'lucide-vue-next'
import { Button, Badge, Card, Input, Label, Select, Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui'
import axios from 'axios'
import MarkdownIt from 'markdown-it'

const { toast } = useToast()
const md = new MarkdownIt({ html: true, linkify: true, typographer: true, breaks: true })
const API_BASE = '/api'

const form = reactive({ symbol: '', analysis_type: 'ai', days: 60 })
const expandedCards = ref({})
const detailDialog = reactive({ visible: false, type: 'code', content: '', title: '' })
const analyzing = ref(false)
const analysisResult = ref(null)
const streamEvents = ref([])
const agentStatus = reactive({ llm_configured: false, llm_model: '', initialized: false })

const showDetail = (type, content, title) => {
  detailDialog.type = type === 'thought' ? 'text' : 'code'
  detailDialog.content = content; detailDialog.title = title; detailDialog.visible = true
}
const formatPreview = (text, maxLength = 300) => { if (!text) return ''; if (text.length <= maxLength) return text; return text.substring(0, maxLength) + '...' }

onMounted(async () => {
  try {
    const res = await axios.get(`${API_BASE}/agent/status`)
    if (res.data.code === 200) {
      agentStatus.llm_configured = res.data.data.llm_configured
      agentStatus.llm_model = res.data.data.llm_model
      agentStatus.initialized = res.data.data.agent_initialized
    }
  } catch (e) { console.error(e) }
})

const handleAnalyze = async () => {
  if (!form.symbol) { toast({ title: '请输入股票代码', variant: 'destructive' }); return }
  if (!/^\d{6}$/.test(form.symbol)) { toast({ title: '股票代码格式不正确（6 位数字）', variant: 'destructive' }); return }
  analyzing.value = true; analysisResult.value = null; streamEvents.value = []
  await startStreamAnalysis()
}

const startStreamAnalysis = async () => {
  try {
    const response = await fetch(`${API_BASE}/agent/analyze/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol: form.symbol, analysis_type: form.analysis_type, days: form.days, use_ai: true })
    })
    if (!response.ok) throw new Error('流式分析请求失败')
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
          try { processStreamEvent(JSON.parse(line.slice(6))) } catch (e) {}
        }
      }
    }
    toast({ title: '分析完成' })
  } catch (error) {
    toast({ title: '分析失败', description: error.message, variant: 'destructive' })
  } finally {
    analyzing.value = false
  }
}

const processStreamEvent = (event) => {
  streamEvents.value.push({ ...event, time: new Date().toLocaleTimeString() })
  if (event.type === 'end') {
    analysisResult.value = { success: event.success, symbol: form.symbol, data: { ai_generated: true, report: event.content }, errors: event.errors, analysis_type: form.analysis_type }
  }
  setTimeout(() => {
    const timeline = document.querySelector('.event-timeline')
    if (timeline) timeline.scrollTop = timeline.scrollHeight
  }, 100)
}

const formatReport = (report) => { if (!report) return ''; return md.render(report) }

const getEventTitle = (event) => ({ start: '开始分析', thinking: 'AI 思考中', tool_call: '调用工具', tool_result: event.success ? '工具执行成功' : '工具执行失败', thought: 'AI 分析', end: '分析完成', error: '出现错误' }[event.type] || '事件')

const getEventCardClass = (type) => {
  const map = { thinking: 'border-blue-200 bg-blue-50/50 dark:border-blue-800 dark:bg-blue-950/30', tool_call: 'border-yellow-200 bg-yellow-50/50 dark:border-yellow-800 dark:bg-yellow-950/30', tool_result: 'border-green-200 bg-green-50/50 dark:border-green-800 dark:bg-green-950/30', thought: 'border-gray-200 bg-gray-50/50 dark:border-gray-700 dark:bg-gray-900/30', end: 'border-green-300 bg-green-100/50 dark:border-green-700 dark:bg-green-900/30', error: 'border-red-200 bg-red-50/50 dark:border-red-800 dark:bg-red-950/30' }
  return map[type] || 'border-border bg-card'
}
</script>

<style scoped>
.markdown-content :deep(h1), .markdown-content :deep(h2), .markdown-content :deep(h3) { font-weight: 600; margin-top: 1rem; margin-bottom: 0.5rem; }
.markdown-content :deep(h1) { font-size: 1.25rem; }
.markdown-content :deep(h2) { font-size: 1.1rem; border-bottom: 1px solid hsl(var(--border)); padding-bottom: 0.25rem; }
.markdown-content :deep(h3) { font-size: 1rem; }
.markdown-content :deep(p) { margin: 0.5rem 0; line-height: 1.7; }
.markdown-content :deep(ul), .markdown-content :deep(ol) { padding-left: 1.5rem; margin: 0.5rem 0; }
.markdown-content :deep(code) { background: hsl(var(--muted)); padding: 0.1em 0.4em; border-radius: 3px; font-size: 0.85em; }
.markdown-content :deep(pre) { background: #1e1e1e; color: #d4d4d4; padding: 1rem; border-radius: 6px; overflow-x: auto; }
.markdown-content :deep(table) { width: 100%; border-collapse: collapse; margin: 0.75rem 0; }
.markdown-content :deep(th), .markdown-content :deep(td) { border: 1px solid hsl(var(--border)); padding: 0.4rem 0.75rem; text-align: left; }
.markdown-content :deep(th) { background: hsl(var(--muted)); font-weight: 600; }
.markdown-content :deep(blockquote) { border-left: 3px solid hsl(var(--primary)); padding: 0.5rem 1rem; margin: 0.75rem 0; background: hsl(var(--muted)/0.3); }
</style>
