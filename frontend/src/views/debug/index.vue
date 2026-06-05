<template>
  <div class="flex flex-col overflow-hidden p-4 gap-4" style="height: calc(100vh - 52px)">
    <!-- Header -->
    <div class="flex items-center justify-between flex-shrink-0">
      <h1 class="text-lg font-bold">LLM &amp; Tool 调试台</h1>
      <div class="flex gap-2">
        <Button variant="outline" :disabled="loading" @click="clearChat">
          <RefreshCw class="w-4 h-4 mr-1" />
          清空对话
        </Button>
        <Button @click="showSettings = true">
          <Settings class="w-4 h-4 mr-1" />
          设置
        </Button>
      </div>
    </div>

    <!-- Chat area -->
    <div class="flex-1 overflow-y-auto border border-border rounded-md bg-muted/10 px-5 py-4 space-y-5" ref="chatContainerRef">
      <div v-if="messages.length === 0" class="flex flex-col items-center justify-center h-full text-muted-foreground">
        <MessageSquare class="w-8 h-8 mb-3 opacity-20" />
        <p class="text-sm">发送消息开始对话</p>
      </div>

      <div v-for="(msg, index) in messages" :key="index" :class="['flex gap-3', msg.role === 'user' ? 'flex-row-reverse' : '']">
        <!-- Avatar -->
        <div class="w-9 h-9 rounded-full bg-muted flex items-center justify-center flex-shrink-0">
          <User v-if="msg.role === 'user'" class="w-5 h-5 text-muted-foreground" />
          <Cpu v-else class="w-5 h-5 text-muted-foreground" />
        </div>

        <!-- Content bubble -->
        <div :class="['max-w-[70%] rounded-xl px-4 py-3 text-sm leading-relaxed', msg.role === 'user' ? 'bg-primary text-primary-foreground rounded-tr-sm' : 'bg-muted/50 rounded-tl-sm']">
          <!-- Image -->
          <div v-if="msg.image" class="mb-2">
            <img :src="msg.image" class="max-w-[300px] max-h-[200px] rounded-lg object-contain" />
          </div>

          <!-- Text content (markdown) -->
          <div class="message-text prose-sm" v-html="renderMarkdown(msg.content)"></div>

          <!-- Tool calls -->
          <div v-if="msg.tool_calls && msg.tool_calls.length > 0" class="mt-2.5 pt-2.5 border-t border-border/50 space-y-1.5">
            <div v-for="(tc, idx) in msg.tool_calls" :key="idx" class="flex items-center gap-2">
              <Badge variant="warning" class="text-xs">{{ tc.tool }}</Badge>
              <span class="text-xs text-muted-foreground font-mono truncate">{{ tc.args }}</span>
            </div>
          </div>

          <!-- Tool results -->
          <div v-if="msg.tool_results && msg.tool_results.length > 0" class="mt-2.5 space-y-2">
            <div v-for="(tr, idx) in msg.tool_results" :key="idx" class="space-y-1">
              <Badge :variant="tr.success ? 'success' : 'destructive'" class="text-xs">{{ tr.tool }}</Badge>

              <!-- K-line prediction special display -->
              <div v-if="isKlinePrediction(tr)" class="mt-1.5 p-3 bg-gradient-to-br from-muted/40 to-muted/70 rounded-lg border border-border">
                <div class="flex justify-between items-center mb-2.5 pb-2 border-b border-border">
                  <span class="text-base font-bold">{{ tr.result.symbol }}</span>
                  <span class="text-xs text-muted-foreground">{{ tr.result.period }} | 预测 {{ tr.result.pred_len }} 根 K 线</span>
                </div>
                <div class="flex gap-5 mb-2.5">
                  <div class="flex flex-col items-center">
                    <span class="text-xs text-muted-foreground mb-1">最新预测价</span>
                    <span class="text-base font-bold">{{ tr.result.latest_price }}</span>
                  </div>
                  <div class="flex flex-col items-center">
                    <span class="text-xs text-muted-foreground mb-1">预测涨跌幅</span>
                    <span :class="['text-base font-bold', tr.result.total_change >= 0 ? 'text-green-600' : 'text-red-500']">
                      {{ tr.result.total_change >= 0 ? '+' : '' }}{{ tr.result.total_change }}%
                    </span>
                  </div>
                  <div class="flex flex-col items-center">
                    <span class="text-xs text-muted-foreground mb-1">趋势判断</span>
                    <Badge :variant="getTrendTagVariant(tr.result.trend)" class="text-xs">{{ tr.result.trend_desc }}</Badge>
                  </div>
                </div>
                <details class="text-xs">
                  <summary class="cursor-pointer text-primary hover:underline">查看详细预测数据</summary>
                  <div class="overflow-auto max-h-[250px] mt-1.5">
                    <table class="w-full text-xs border-collapse">
                      <thead class="bg-muted/50 sticky top-0">
                        <tr>
                          <th class="px-2 py-1 text-left border border-border">日期</th>
                          <th class="px-2 py-1 text-left border border-border">开盘</th>
                          <th class="px-2 py-1 text-left border border-border">最高</th>
                          <th class="px-2 py-1 text-left border border-border">最低</th>
                          <th class="px-2 py-1 text-left border border-border">收盘</th>
                          <th class="px-2 py-1 text-left border border-border">成交量</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="row in tr.result.predictions" :key="row.date" class="border-t border-border hover:bg-muted/30">
                          <td class="px-2 py-1 border border-border">{{ row.date }}</td>
                          <td class="px-2 py-1 border border-border">{{ row.open }}</td>
                          <td class="px-2 py-1 border border-border">{{ row.high }}</td>
                          <td class="px-2 py-1 border border-border">{{ row.low }}</td>
                          <td class="px-2 py-1 border border-border">{{ row.close }}</td>
                          <td class="px-2 py-1 border border-border">{{ row.volume }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </details>
              </div>

              <!-- Raw result -->
              <pre v-else class="mt-1 p-2 bg-background border border-border rounded text-xs max-h-[200px] overflow-auto whitespace-pre-wrap break-all">{{ tr.result }}</pre>
            </div>
          </div>
        </div>
      </div>

      <!-- Loading indicator -->
      <div v-if="loading" class="flex gap-3">
        <div class="w-9 h-9 rounded-full bg-muted flex items-center justify-center flex-shrink-0">
          <Cpu class="w-5 h-5 text-muted-foreground" />
        </div>
        <div class="bg-muted/50 rounded-xl rounded-tl-sm px-4 py-3 text-sm space-y-2">
          <p class="text-muted-foreground italic">思考中...</p>
          <Button size="sm" variant="destructive" @click="stopChat">
            <X class="w-3 h-3 mr-1" />
            停止
          </Button>
        </div>
      </div>
    </div>

    <!-- Image preview -->
    <div v-if="previewImage" class="flex items-center gap-2 px-2 py-2 border border-border rounded-md bg-muted/20 flex-shrink-0">
      <img :src="previewImage" class="max-h-[80px] rounded-lg object-contain" />
      <Button size="sm" variant="ghost" @click="removeImage" class="text-muted-foreground hover:text-destructive">
        <X class="w-4 h-4" />
      </Button>
    </div>

    <!-- Input area -->
    <div class="flex-shrink-0 border border-border rounded-md bg-background">
      <div class="flex gap-2 items-start p-3">
        <label class="cursor-pointer flex-shrink-0">
          <input type="file" accept="image/*" class="hidden" @change="handleImageSelect" :disabled="loading" />
          <div class="w-8 h-8 rounded border border-border flex items-center justify-center hover:bg-muted transition-colors">
            <ImageIcon class="w-4 h-4 text-muted-foreground" />
          </div>
        </label>
        <textarea
          v-model="userInput"
          rows="3"
          placeholder="输入消息... (Enter 换行，点击按钮发送)"
          :disabled="loading"
          class="flex-1 resize-none bg-transparent text-sm outline-none placeholder:text-muted-foreground disabled:opacity-50"
        />
      </div>
      <div class="flex items-center justify-between px-3 pb-2.5 border-t border-border/50 pt-2">
        <span class="text-xs text-muted-foreground">已启用 {{ enabledTools.length }} 个工具</span>
        <Button @click="sendMessage" :loading="loading" :disabled="!userInput.trim() && !previewImage">发送</Button>
      </div>
    </div>

    <!-- Settings Dialog -->
    <Dialog v-model="showSettings">
      <DialogContent class="max-w-2xl max-h-[85vh] overflow-hidden flex flex-col">
        <DialogHeader>
          <DialogTitle>调试配置</DialogTitle>
        </DialogHeader>

        <div class="overflow-y-auto flex-1 pr-1 space-y-5">
          <!-- LLM Config -->
          <div>
            <div class="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3 flex items-center gap-2">
              <div class="h-px flex-1 bg-border"></div>
              LLM 配置
              <div class="h-px flex-1 bg-border"></div>
            </div>
            <div class="space-y-3">
              <div class="space-y-1.5">
                <Label>Base URL</Label>
                <Input v-model="settings.base_url" placeholder="如：https://api.siliconflow.cn/v1" />
              </div>
              <div class="space-y-1.5">
                <Label>API Key</Label>
                <Input v-model="settings.api_key" type="password" placeholder="输入 API Key" />
              </div>
              <div class="space-y-1.5">
                <Label>模型</Label>
                <Input v-model="settings.model" placeholder="如：Qwen/Qwen2.5-7B-Instruct" />
              </div>
              <div class="space-y-1.5">
                <Label>Temperature ({{ settings.temperature.toFixed(1) }})</Label>
                <Slider v-model="settings.temperature" :min="0" :max="1" :step="0.1" class="w-full" />
              </div>
              <div class="space-y-1.5">
                <Label>Max Tokens</Label>
                <input type="number" v-model.number="settings.max_tokens" min="100" max="8000" step="100" class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
              </div>
            </div>
          </div>

          <!-- Tools -->
          <div>
            <div class="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3 flex items-center gap-2">
              <div class="h-px flex-1 bg-border"></div>
              工具选择
              <div class="h-px flex-1 bg-border"></div>
            </div>
            <div class="flex flex-wrap gap-3">
              <label v-for="tool in availableTools" :key="tool.name" class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" v-model="tool.enabled" @change="updateEnabledTools" class="rounded border-border" />
                <span class="text-sm">{{ tool.label }}</span>
              </label>
            </div>
          </div>

          <!-- MCP Servers -->
          <div>
            <div class="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3 flex items-center gap-2">
              <div class="h-px flex-1 bg-border"></div>
              MCP Server
              <div class="h-px flex-1 bg-border"></div>
            </div>
            <div class="flex flex-wrap gap-3">
              <label v-for="server in availableMcpServers" :key="server.name" class="flex items-start gap-2 cursor-pointer">
                <input type="checkbox" v-model="server.enabled" class="mt-0.5 rounded border-border" />
                <div>
                  <div class="text-sm">{{ server.label }}</div>
                  <div class="text-xs text-muted-foreground">{{ server.description }}</div>
                </div>
              </label>
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" @click="showSettings = false">取消</Button>
          <Button @click="saveSettings">保存配置</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue'
import { Settings, User, Cpu, Image as ImageIcon, X, RefreshCw, MessageSquare } from 'lucide-vue-next'
import { Button, Badge, Input, Label, Slider, Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import MarkdownIt from 'markdown-it'

const { toast } = useToast()
const md = new MarkdownIt({ html: true, linkify: true, typographer: true, breaks: true })
const API_BASE = '/api'

const chatContainerRef = ref(null)
const showSettings = ref(false)
const loading = ref(false)
const userInput = ref('')
const messages = ref([])
const previewImage = ref(null)
const abortController = ref(null)

const availableTools = ref([])
const enabledTools = ref([])
const availableMcpServers = ref([])

const settings = reactive({
  base_url: '',
  api_key: '',
  model: 'Qwen/Qwen2.5-7B-Instruct',
  temperature: 0.1,
  max_tokens: 500
})

const loadAvailableTools = async () => {
  try {
    const res = await fetch(`${API_BASE}/debug/tools`)
    const data = await res.json()
    if (data.code === 200) {
      availableTools.value = data.data.map(tool => ({ ...tool, enabled: true }))
    }
  } catch (e) { console.error('加载工具列表失败:', e) }
}

const loadAvailableMcpServers = async () => {
  try {
    const res = await fetch(`${API_BASE}/debug/mcp-servers`)
    const data = await res.json()
    if (data.code === 200) {
      availableMcpServers.value = data.data.map(server => ({ ...server, enabled: true }))
    }
  } catch (e) { console.error('加载 MCP Server 列表失败:', e) }
}

onMounted(async () => {
  await Promise.all([loadAvailableTools(), loadAvailableMcpServers()])
  await loadSettings()
})

const loadSettings = async () => {
  try {
    const saved = localStorage.getItem('debug_settings')
    if (saved) {
      const parsed = JSON.parse(saved)
      Object.assign(settings, parsed.settings || {})
      if (parsed.tool_states) {
        availableTools.value.forEach(tool => {
          if (parsed.tool_states.hasOwnProperty(tool.name)) tool.enabled = parsed.tool_states[tool.name]
        })
      }
      if (parsed.mcp_states) {
        availableMcpServers.value.forEach(server => {
          if (parsed.mcp_states.hasOwnProperty(server.name)) server.enabled = parsed.mcp_states[server.name]
        })
      }
      updateEnabledTools()
      if (settings.api_key) await syncConfigToBackend()
    } else {
      updateEnabledTools()
    }
  } catch (e) { console.error('加载配置失败:', e) }
}

const syncConfigToBackend = async () => {
  try {
    const enabledMcpServers = availableMcpServers.value
      .filter(s => s.enabled)
      .map(s => ({ name: s.name, label: s.label, description: s.description, command: s.command, port: s.port, enabled: true }))
    await fetch(`${API_BASE}/debug/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        llm_config: { base_url: settings.base_url, api_key: settings.api_key, model: settings.model, temperature: settings.temperature, max_tokens: settings.max_tokens },
        enabled_tools: enabledTools.value,
        enabled_mcp_servers: enabledMcpServers
      })
    })
  } catch (e) { console.error('同步配置到后端失败:', e) }
}

const updateEnabledTools = () => {
  enabledTools.value = availableTools.value.filter(t => t.enabled).map(t => t.name)
}

const saveSettings = async () => {
  try {
    const toolStates = {}
    availableTools.value.forEach(t => { toolStates[t.name] = t.enabled })
    const mcpStates = {}
    availableMcpServers.value.forEach(s => { mcpStates[s.name] = s.enabled })
    localStorage.setItem('debug_settings', JSON.stringify({ settings: { ...settings }, tool_states: toolStates, mcp_states: mcpStates }))
    await fetch(`${API_BASE}/debug/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        llm_config: { base_url: settings.base_url, api_key: settings.api_key, model: settings.model, temperature: settings.temperature, max_tokens: settings.max_tokens },
        enabled_tools: enabledTools.value,
        enabled_mcp_servers: availableMcpServers.value.filter(s => s.enabled).map(s => ({ name: s.name, label: s.label, description: s.description, command: s.command, port: s.port, enabled: true }))
      })
    })
    updateEnabledTools()
    showSettings.value = false
    toast({ title: '配置已保存' })
  } catch (e) { toast({ title: '保存配置失败：' + e.message, variant: 'destructive' }) }
}

const renderMarkdown = (text) => { if (!text) return ''; return md.render(text) }

const scrollToBottom = () => {
  nextTick(() => { if (chatContainerRef.value) chatContainerRef.value.scrollTop = chatContainerRef.value.scrollHeight })
}

const handleImageSelect = (e) => {
  const file = e.target.files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = (ev) => { previewImage.value = ev.target.result }
  reader.readAsDataURL(file)
}

const removeImage = () => { previewImage.value = null }
const clearChat = () => { messages.value = []; previewImage.value = null }

const buildConversationHistory = () => {
  const history = []
  for (const msg of messages.value) {
    if (msg.role === 'user') {
      if (msg.image) {
        history.push({ role: 'user', content: [{ type: 'image_url', image_url: { url: msg.image } }, { type: 'text', text: msg.content || '请分析这张图片' }] })
      } else {
        history.push({ role: 'user', content: msg.content })
      }
    } else if (msg.role === 'assistant') {
      history.push({ role: 'assistant', content: msg.content })
    }
  }
  return history
}

const sendMessage = async () => {
  const content = userInput.value.trim()
  const image = previewImage.value
  if ((!content && !image) || loading.value) return

  messages.value.push({ role: 'user', content, image: image || null })
  userInput.value = ''
  previewImage.value = null
  loading.value = true
  scrollToBottom()

  abortController.value = new AbortController()
  try {
    const conversationHistory = buildConversationHistory()
    const response = await fetch(`${API_BASE}/debug/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: conversationHistory, enabled_tools: enabledTools.value }),
      signal: abortController.value.signal
    })
    if (!response.ok) throw new Error('请求失败')

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    const assistantMsg = { role: 'assistant', content: '', tool_calls: [], tool_results: [] }
    messages.value.push(assistantMsg)

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n'); buffer = lines.pop() || ''
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try { handleStreamEvent(JSON.parse(line.slice(6)), assistantMsg); scrollToBottom() } catch (e) { console.error('解析事件失败:', e) }
        }
      }
    }
  } catch (e) {
    if (e.name === 'AbortError') {
      const lastMsg = messages.value[messages.value.length - 1]
      if (lastMsg.role === 'assistant' && !lastMsg.content) lastMsg.content = '[已停止]'
    } else {
      toast({ title: '对话失败：' + e.message, variant: 'destructive' })
      messages.value.push({ role: 'assistant', content: `错误：${e.message}`, tool_calls: [], tool_results: [] })
    }
  } finally {
    loading.value = false
    abortController.value = null
    scrollToBottom()
  }
}

const stopChat = () => { if (abortController.value) abortController.value.abort() }

const handleStreamEvent = (event, assistantMsg) => {
  const lastMsg = messages.value[messages.value.length - 1]
  if (event.type === 'content') {
    lastMsg.content += event.delta
  } else if (event.type === 'tool_call') {
    lastMsg.tool_calls.push({ tool: event.tool, args: JSON.stringify(event.arguments) })
  } else if (event.type === 'tool_result') {
    let resultData = event.success ? JSON.stringify(event.result, null, 2) : event.error
    if (event.success && event.tool === 'kline_predictor') {
      try { resultData = typeof event.result === 'string' ? JSON.parse(event.result) : event.result } catch (e) {}
    }
    lastMsg.tool_results.push({ tool: event.tool, success: event.success, result: resultData })
  } else if (event.type === 'error') {
    lastMsg.content += `\n\n[错误] ${event.message}`
  }
}

const isKlinePrediction = (tr) => tr.tool === 'kline_predictor' && tr.result && typeof tr.result === 'object' && tr.result.predictions

const getTrendTagVariant = (trend) => {
  const map = { strong_bullish: 'success', bullish: 'success', neutral: 'secondary', bearish: 'destructive', strong_bearish: 'destructive' }
  return map[trend] || 'secondary'
}
</script>

<style scoped>
.message-text :deep(p) { margin: 0 0 6px 0; }
.message-text :deep(p:last-child) { margin-bottom: 0; }
.message-text :deep(pre) { background: hsl(var(--muted)); padding: 8px; border-radius: 4px; overflow-x: auto; font-size: 13px; }
.message-text :deep(code) { background: hsl(var(--muted)); padding: 2px 4px; border-radius: 3px; font-size: 13px; }
.message-text :deep(ul), .message-text :deep(ol) { padding-left: 20px; margin: 6px 0; }
.message-text :deep(table) { border-collapse: collapse; width: 100%; margin: 6px 0; }
.message-text :deep(th), .message-text :deep(td) { border: 1px solid hsl(var(--border)); padding: 5px 8px; text-align: left; }
.message-text :deep(th) { background: hsl(var(--muted)); }
</style>
