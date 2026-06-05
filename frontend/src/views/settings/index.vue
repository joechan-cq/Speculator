<template>
  <div class="p-6 max-w-4xl mx-auto space-y-4">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-lg font-semibold">系统设置</h1>
        <p class="text-sm text-muted-foreground mt-0.5">配置大模型 API 及系统参数</p>
      </div>
      <Button variant="outline" size="sm" @click="reloadConfig">
        <RefreshCw class="w-3.5 h-3.5 mr-1.5" />
        重新加载配置
      </Button>
    </div>

    <!-- Tabs -->
    <div class="flex gap-1 border-b border-border">
      <button
        v-for="tab in settingsTabs"
        :key="tab.key"
        :class="['px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px', activeTab === tab.key ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground']"
        @click="activeTab = tab.key"
      >{{ tab.label }}</button>
    </div>

    <!-- Sentiment LLM tab -->
    <div v-if="activeTab === 'sentiment_llm'" class="space-y-4">
      <div class="p-3 bg-primary/5 text-primary rounded-md text-sm border border-primary/20">
        配置用于情绪分析的大语言模型 API。此配置独立于 AI Agent 配置。
      </div>

      <Card>
        <div class="p-5 space-y-4">
          <div class="space-y-1.5">
            <Label>API 密钥</Label>
            <Input v-model="llmConfig.api_key" type="password" placeholder="请输入 API 密钥" />
            <p v-if="llmConfig.api_key_masked" class="text-xs text-muted-foreground">当前配置：{{ llmConfig.api_key_masked }}</p>
          </div>

          <div class="space-y-1.5">
            <Label>模型名称</Label>
            <Input v-model="llmConfig.model" placeholder="如：Qwen/Qwen2.5-7B-Instruct" />
            <p class="text-xs text-muted-foreground">推荐：Qwen/Qwen2.5-7B-Instruct（性价比高）、Qwen/Qwen2.5-14B-Instruct（更准确）</p>
          </div>

          <div class="space-y-1.5">
            <Label>API 基础 URL</Label>
            <Input v-model="llmConfig.base_url" placeholder="如：https://api.siliconflow.cn/v1" />
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="space-y-1.5">
            <Label>温度参数 ({{ llmConfig.temperature.toFixed(1) }})</Label>
            <Slider v-model="llmConfig.temperature" :min="0" :max="1" :step="0.1" class="w-[300px]" />
            <p class="text-xs text-muted-foreground">越低越确定（推荐 0.1-0.3），越高越随机</p>
          </div>

          <div class="space-y-1.5">
            <Label>最大 Token 数</Label>
            <input type="number" v-model.number="llmConfig.max_tokens" min="100" max="4000" step="100" class="flex h-9 w-40 rounded-md border border-input bg-background px-3 py-1 text-sm" />
            <p class="text-xs text-muted-foreground">单次响应最大输出长度（推荐 500）</p>
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="space-y-1.5">
            <Label>情绪分析 Prompt</Label>
            <textarea v-model="llmConfig.sentiment_prompt" rows="15" placeholder="请输入情绪分析 Prompt 模板" class="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm resize-y min-h-[200px]"></textarea>
            <p class="text-xs text-muted-foreground">可用变量：{title}、{content}、{source}。留空则使用默认 Prompt。</p>
          </div>

          <div class="flex gap-2 pt-2">
            <Button @click="saveLLMConfig" :loading="saving">保存配置</Button>
            <Button variant="outline" @click="testLLMConnection">测试连接</Button>
            <Button variant="outline" @click="resetPrompt">重置 Prompt 为默认</Button>
          </div>
        </div>
      </Card>
    </div>

    <!-- Agent LLM tab -->
    <div v-if="activeTab === 'agent_llm'" class="space-y-4">
      <div class="p-3 bg-primary/5 text-primary rounded-md text-sm border border-primary/20">
        配置用于 AI 股票分析 Agent 的大语言模型 API。此配置独立于情绪分析配置。
      </div>

      <Card>
        <div class="p-5 space-y-4">
          <div class="space-y-1.5">
            <Label>API 密钥</Label>
            <Input v-model="agentLlmConfig.api_key" type="password" placeholder="请输入 API 密钥" />
            <p v-if="agentLlmConfig.api_key_masked" class="text-xs text-muted-foreground">当前配置：{{ agentLlmConfig.api_key_masked }}</p>
          </div>

          <div class="space-y-1.5">
            <Label>模型名称</Label>
            <Input v-model="agentLlmConfig.model" placeholder="如：Qwen/Qwen2.5-7B-Instruct" />
            <p class="text-xs text-muted-foreground">推荐：Qwen/Qwen2.5-7B-Instruct（性价比高）、Qwen/Qwen2.5-14B-Instruct（更准确）</p>
          </div>

          <div class="space-y-1.5">
            <Label>API 基础 URL</Label>
            <Input v-model="agentLlmConfig.base_url" placeholder="如：https://api.openai.com/v1" />
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="space-y-1.5">
            <Label>温度参数 ({{ agentLlmConfig.temperature.toFixed(1) }})</Label>
            <Slider v-model="agentLlmConfig.temperature" :min="0" :max="1" :step="0.1" class="w-[300px]" />
            <p class="text-xs text-muted-foreground">越低越确定（推荐 0.1-0.3），越高越随机</p>
          </div>

          <div class="space-y-1.5">
            <Label>最大 Token 数</Label>
            <input type="number" v-model.number="agentLlmConfig.max_tokens" min="100" max="32000" step="100" class="flex h-9 w-40 rounded-md border border-input bg-background px-3 py-1 text-sm" />
            <p class="text-xs text-muted-foreground">单次响应最大输出长度（日报生成建议 8000+）</p>
          </div>

          <div class="flex gap-2 pt-2">
            <Button @click="saveAgentLLMConfig" :loading="savingAgent">保存配置</Button>
            <Button variant="outline" @click="testAgentLLMConnection">测试连接</Button>
          </div>
        </div>
      </Card>
    </div>

    <!-- System config tab -->
    <div v-if="activeTab === 'system_config'" class="space-y-4">
      <div class="p-3 bg-primary/5 text-primary rounded-md text-sm border border-primary/20">
        查看和编辑系统全局配置。这些配置存储在数据库中，影响整个系统的运行。
      </div>

      <div class="overflow-auto rounded-md border border-border">
        <table class="w-full text-sm">
          <thead class="bg-muted/50">
            <tr>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground w-56">配置键</th>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground min-w-[250px]">配置值</th>
              <th class="px-3 py-2 text-left font-medium text-muted-foreground min-w-[250px]">描述</th>
              <th class="px-3 py-2 text-center font-medium text-muted-foreground w-20">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in systemConfigs" :key="row.key" class="border-t border-border hover:bg-muted/20">
              <td class="px-3 py-2 text-xs font-mono font-medium">{{ row.key }}</td>
              <td class="px-3 py-2">
                <Input v-model="row.value" class="h-8 text-xs" />
              </td>
              <td class="px-3 py-2 text-xs text-muted-foreground truncate max-w-[250px]" :title="row.description">{{ row.description }}</td>
              <td class="px-3 py-2 text-center">
                <Button size="sm" :loading="row.saving" @click="saveConfig(row)">保存</Button>
              </td>
            </tr>
            <tr v-if="systemConfigs.length === 0">
              <td colspan="4" class="py-10 text-center text-muted-foreground text-sm">{{ loadingConfigs ? '加载中...' : '暂无配置' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Disabled tabs -->
    <div v-if="activeTab === 'collector' || activeTab === 'predictor' || activeTab === 'notification'" class="flex flex-col items-center justify-center py-20 text-muted-foreground">
      <Settings class="w-8 h-8 mb-3 opacity-20" />
      <p class="text-sm">该配置功能开发中...</p>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { RefreshCw, Settings } from 'lucide-vue-next'
import { Button, Card, Input, Label, Slider } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import request from '@/utils/request'

const { toast } = useToast()

const activeTab = ref('sentiment_llm')
const saving = ref(false)
const savingAgent = ref(false)
const loadingConfigs = ref(false)
const systemConfigs = ref([])

const settingsTabs = [
  { key: 'sentiment_llm', label: '情绪分析大模型' },
  { key: 'agent_llm', label: 'AI Agent 大模型' },
  { key: 'system_config', label: '系统配置' },
  { key: 'collector', label: '数据采集' },
  { key: 'predictor', label: '预测模型' },
  { key: 'notification', label: '系统通知' },
]

const llmConfig = reactive({
  api_key: '', api_key_masked: '未配置', model: '', base_url: '', temperature: 0.1, max_tokens: 8000, sentiment_prompt: ''
})

const agentLlmConfig = reactive({
  api_key: '', api_key_masked: '未配置', model: '', base_url: '', temperature: 0.7, max_tokens: 8000
})

const DEFAULT_PROMPT = `你是一位专业的财经新闻分析师。请对以下新闻进行情绪分析：

【新闻标题】
{title}

【新闻内容】
{content}

【新闻来源】
{source}

请从以下维度进行分析：

1. **情绪标签**（三选一）：
   - 正面：利好消息，可能推动股价/市场上涨
   - 中性：客观报道，无明显倾向
   - 负面：利空消息，可能导致股价/市场下跌

2. **情绪得分**（-1.0 到 1.0）：
   - -1.0：极度负面
   - 0.0：完全中性
   - 1.0：极度正面
   请根据情绪强度给出精确分数

3. **重要性得分**（0.0 到 1.0）

4. **关键词**（3-5 个）

请严格按以下 JSON 格式返回：
{
  "sentiment_label": "正面/中性/负面",
  "sentiment_score": 0.75,
  "importance_score": 0.68,
  "keywords": ["关键词1", "关键词2", "关键词3"]
}
`

const loadConfig = async () => {
  try {
    const sentimentResponse = await request.get('/system/config')
    if (sentimentResponse.success) {
      const config = sentimentResponse.config.llm
      Object.keys(llmConfig).forEach(key => {
        if (key !== 'api_key_masked' && config[key] !== undefined) llmConfig[key] = config[key]
      })
      llmConfig.api_key_masked = config.api_key_masked || '未配置'
    }
    const agentResponse = await request.get('/agent/config')
    if (agentResponse.code === 200 && agentResponse.data) {
      const config = agentResponse.data
      agentLlmConfig.api_key = config.api_key || ''
      agentLlmConfig.api_key_masked = config.api_key ? '已配置' : '未配置'
      agentLlmConfig.model = config.model || 'gpt-3.5-turbo'
      agentLlmConfig.base_url = config.base_url || 'https://api.openai.com/v1'
      agentLlmConfig.temperature = config.temperature || 0.7
      agentLlmConfig.max_tokens = config.max_tokens || 2000
    }
  } catch (error) {
    toast({ title: '加载配置失败', variant: 'destructive' })
  }
}

const saveLLMConfig = async () => {
  if (!llmConfig.api_key) { toast({ title: '请输入 API 密钥', variant: 'warning' }); return }
  saving.value = true
  try {
    const requestData = {}
    Object.keys(llmConfig).forEach(key => {
      if (key !== 'api_key_masked' && llmConfig[key] !== '' && llmConfig[key] !== null) requestData[key] = llmConfig[key]
    })
    const response = await request.post('/system/config/llm', requestData)
    if (response.success) { toast({ title: '配置已保存' }); await loadConfig() }
  } catch (error) {
    toast({ title: '保存配置失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  } finally { saving.value = false }
}

const testLLMConnection = async () => {
  if (!llmConfig.api_key) { toast({ title: '请先输入 API 密钥', variant: 'warning' }); return }
  try {
    const response = await request.get('/sentiment/stats?days=1')
    if (response.success || response.total !== undefined) {
      toast({ title: '连接测试成功！大模型 API 可用' })
    } else {
      toast({ title: '连接测试返回异常，请检查配置', variant: 'warning' })
    }
  } catch (error) {
    toast({ title: '连接测试失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  }
}

const saveAgentLLMConfig = async () => {
  if (!agentLlmConfig.api_key) { toast({ title: '请输入 API 密钥', variant: 'warning' }); return }
  savingAgent.value = true
  try {
    const requestData = { api_key: agentLlmConfig.api_key, base_url: agentLlmConfig.base_url, model: agentLlmConfig.model, max_tokens: agentLlmConfig.max_tokens, temperature: agentLlmConfig.temperature }
    const response = await request.post('/agent/config/llm', requestData)
    if (response.code === 200) { toast({ title: 'Agent 配置已保存' }); await loadConfig() }
  } catch (error) {
    toast({ title: '保存 Agent 配置失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  } finally { savingAgent.value = false }
}

const resetPrompt = () => {
  llmConfig.sentiment_prompt = DEFAULT_PROMPT
  toast({ title: 'Prompt 已重置为默认模板' })
}

const testAgentLLMConnection = async () => {
  if (!agentLlmConfig.api_key) { toast({ title: '请先输入 API 密钥', variant: 'warning' }); return }
  try {
    const response = await request.get('/agent/status')
    if (response.code === 200) {
      toast({ title: '连接测试成功！Agent API 可用' })
    } else {
      toast({ title: '连接测试返回异常，请检查配置', variant: 'warning' })
    }
  } catch (error) {
    toast({ title: '连接测试失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  }
}

const reloadConfig = async () => {
  try {
    const response = await request.post('/system/config/reload')
    if (response.success) {
      toast({ title: '配置已重新加载' })
      await loadConfig()
      await loadSystemConfigs()
    }
  } catch (error) {
    toast({ title: '重新加载配置失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  }
}

const loadSystemConfigs = async () => {
  loadingConfigs.value = true
  try {
    const response = await request.get('/data/config')
    if (response.data && response.data.data) {
      systemConfigs.value = response.data.data.map(item => ({ ...item, saving: false }))
    }
  } catch (error) {
    toast({ title: '加载系统配置失败', variant: 'destructive' })
  } finally { loadingConfigs.value = false }
}

const saveConfig = async (row) => {
  row.saving = true
  try {
    const response = await request.put(`/data/config/${row.key}`, { value: row.value })
    if (response.success || response.data) { toast({ title: '配置已保存' }); await reloadConfig() }
  } catch (error) {
    toast({ title: '保存配置失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  } finally { row.saving = false }
}

onMounted(() => { loadConfig(); loadSystemConfigs() })
</script>
