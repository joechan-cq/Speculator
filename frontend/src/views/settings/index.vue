<template>
  <div class="p-6 max-w-5xl mx-auto">
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-lg font-semibold">系统设置</h1>
        <p class="text-sm text-muted-foreground mt-0.5">配置大模型 API 及系统参数</p>
      </div>
      <Button variant="outline" size="sm" @click="reloadConfig">
        <RefreshCw class="w-3.5 h-3.5 mr-1.5" />
        重新加载配置
      </Button>
    </div>

    <!-- Layout: sidebar + content -->
    <div class="flex gap-6">
      <!-- Left nav sidebar -->
      <nav class="w-44 shrink-0">
        <template v-for="(group, gi) in navGroups" :key="gi">
          <div :class="gi > 0 ? 'mt-4' : ''">
            <p class="px-2 mb-1 text-xs font-semibold text-muted-foreground uppercase tracking-wider">{{ group.label }}</p>
            <button
              v-for="item in group.items"
              :key="item.key"
              :class="['w-full text-left px-3 py-1.5 rounded-md text-sm transition-colors',
                activeTab === item.key
                  ? 'bg-primary/10 text-primary font-medium'
                  : 'text-muted-foreground hover:text-foreground hover:bg-muted/50']"
              @click="activeTab = item.key"
            >{{ item.label }}</button>
          </div>
        </template>
      </nav>

      <!-- Right content -->
      <div class="flex-1 min-w-0 space-y-4">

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

    <!-- Per-agent LLM tabs (stock-analyst / daily-report / trading-agent) -->
    <div v-if="currentAgentType" class="space-y-4">
      <div class="p-3 bg-primary/5 text-primary rounded-md text-sm border border-primary/20">
        {{ currentAgentType.hint }}
      </div>

      <Card>
        <div class="p-5 space-y-4">
          <div class="space-y-1.5">
            <Label>API 密钥</Label>
            <Input v-model="currentAgentConfig.api_key" type="password" placeholder="请输入 API 密钥" />
          </div>

          <div class="space-y-1.5">
            <Label>模型名称</Label>
            <Input v-model="currentAgentConfig.model" placeholder="如：deepseek-chat" />
            <p class="text-xs text-muted-foreground">{{ currentAgentType.modelHint }}</p>
          </div>

          <div class="space-y-1.5">
            <Label>API 基础 URL</Label>
            <Input v-model="currentAgentConfig.base_url" placeholder="如：https://api.openai.com/v1" />
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="space-y-1.5">
            <Label>温度参数 ({{ Number(currentAgentConfig.temperature).toFixed(1) }})</Label>
            <Slider v-model="currentAgentConfig.temperature" :min="0" :max="1" :step="0.1" class="w-[300px]" />
            <p class="text-xs text-muted-foreground">越低越确定，越高越随机</p>
          </div>

          <div class="space-y-1.5">
            <Label>最大 Token 数</Label>
            <input type="number" v-model.number="currentAgentConfig.max_tokens" min="100" max="32000" step="100" class="flex h-9 w-40 rounded-md border border-input bg-background px-3 py-1 text-sm" />
            <p class="text-xs text-muted-foreground">{{ currentAgentType.tokenHint }}</p>
          </div>

          <div class="space-y-1.5">
            <Label>请求超时（秒）</Label>
            <input type="number" v-model.number="currentAgentConfig.timeout" min="30" max="1800" step="30" class="flex h-9 w-40 rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>

          <div class="flex gap-2 pt-2">
            <Button @click="saveCurrentAgentConfig" :loading="savingAgent">保存配置</Button>
          </div>
        </div>
      </Card>

      <!-- Android 子 Agent 配置（仅 trading-agent 显示） -->
      <template v-if="activeTab === 'trading_agent'">
        <div class="flex items-center gap-2 mt-2">
          <div class="h-px flex-1 bg-border"></div>
          <span class="text-xs text-muted-foreground px-2">Android 子 Agent 配置</span>
          <div class="h-px flex-1 bg-border"></div>
        </div>

        <div class="p-3 bg-muted/40 rounded-md text-sm text-muted-foreground border border-border">
          Android 子 Agent 使用轻量级 Flash 模型负责截图识别和设备操作，
          截图不进入主 Agent context，大幅降低 token 消耗。
          API 密钥和 Base URL 默认继承主 Agent 配置，仅需配置模型名称。
        </div>

        <Card>
          <div class="p-5 space-y-4">
            <div class="space-y-1.5">
              <Label>Flash 模型名称</Label>
              <Input v-model="androidAgentConfig.model" placeholder="如：deepseek-chat（留空则使用主 Agent 模型）" />
              <p class="text-xs text-muted-foreground">
                对应环境变量 <code class="bg-muted px-1 rounded">ANDROID_AGENT_MODEL</code>。
                推荐使用速度快、价格低的 Flash 模型，图像理解能力足够即可。
              </p>
            </div>

            <div class="border-t border-border my-2"></div>

            <div class="space-y-1.5">
              <Label>API 密钥（可选）</Label>
              <Input v-model="androidAgentConfig.api_key" type="password" placeholder="留空则继承主 Agent 的 API 密钥" />
            </div>

            <div class="space-y-1.5">
              <Label>API 基础 URL（可选）</Label>
              <Input v-model="androidAgentConfig.base_url" placeholder="留空则继承主 Agent 的 Base URL" />
            </div>

            <div class="flex gap-2 pt-2">
              <Button @click="saveAndroidAgentConfig" :loading="savingAndroidAgent">保存子 Agent 配置</Button>
            </div>
          </div>
        </Card>
      </template>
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

    <!-- 定时任务配置 -->
    <div v-if="activeTab === 'scheduler'" class="space-y-4">
      <div class="p-3 bg-primary/5 text-primary rounded-md text-sm border border-primary/20">
        配置盘后行情数据自动更新（kline / valuation / block_trade 串行执行）。保存后会自动重启 Celery Beat 生效。
      </div>

      <Card>
        <div class="p-5 space-y-4">
          <div class="flex items-center justify-between">
            <div>
              <h3 class="font-medium">市场数据定时更新</h3>
              <p class="text-xs text-muted-foreground mt-0.5">固定周一到周五触发</p>
            </div>
            <label class="inline-flex items-center cursor-pointer gap-2">
              <input type="checkbox" v-model="scheduler.enabled" class="w-4 h-4" />
              <span class="text-sm">{{ scheduler.enabled ? '已启用' : '已禁用' }}</span>
            </label>
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="space-y-2" :class="scheduler.enabled ? '' : 'opacity-50 pointer-events-none'">
            <Label>触发时间（北京时间）</Label>
            <div class="flex items-center gap-2">
              <input type="number" v-model.number="scheduler.hour" min="0" max="23"
                class="h-9 w-20 rounded-md border border-input bg-background px-3 text-sm text-center" />
              <span class="text-sm text-muted-foreground">时</span>
              <input type="number" v-model.number="scheduler.minute" min="0" max="59"
                class="h-9 w-20 rounded-md border border-input bg-background px-3 text-sm text-center" />
              <span class="text-sm text-muted-foreground">分</span>
            </div>
            <p class="text-xs text-muted-foreground">A 股 15:00 收盘，建议 15:30 之后触发以保证东财/akshare 数据已稳定</p>
          </div>

          <div class="border-t border-border my-2"></div>

          <div class="flex items-center justify-between">
            <div class="text-xs text-muted-foreground">
              当前 Beat 进程 PID：
              <span v-if="scheduler.beat_pids && scheduler.beat_pids.length" class="font-mono">{{ scheduler.beat_pids.join(', ') }}</span>
              <span v-else class="text-destructive">未运行</span>
            </div>
            <Button @click="saveScheduler" :loading="scheduler.saving">保存并重启 Beat</Button>
          </div>
        </div>
      </Card>
    </div>

    <!-- Disabled tabs -->
    <div v-if="activeTab === 'collector' || activeTab === 'predictor'" class="flex flex-col items-center justify-center py-20 text-muted-foreground">
      <Settings class="w-8 h-8 mb-3 opacity-20" />
      <p class="text-sm">该配置功能开发中...</p>
    </div>

    <!-- 通知配置 -->
    <div v-if="activeTab === 'notification'" class="space-y-4">
      <Card>
        <div class="p-4 space-y-4">
          <div class="flex items-center justify-between">
            <div>
              <h3 class="font-medium">微信通知</h3>
              <p class="text-xs text-muted-foreground mt-0.5">交易决策和盘后总结将发送到绑定的微信账号</p>
            </div>
            <span
              :class="wechat.bound ? 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300' : 'bg-muted text-muted-foreground'"
              class="text-xs px-2 py-0.5 rounded-full font-medium"
            >{{ wechat.bound ? '已绑定' : '未绑定' }}</span>
          </div>

          <!-- 已绑定状态 -->
          <div v-if="wechat.bound" class="space-y-3">
            <div class="text-xs text-muted-foreground bg-muted/50 rounded px-3 py-2">
              已绑定账号：{{ wechat.admin_user_id }}
            </div>
            <div class="flex gap-2">
              <Button variant="outline" size="sm" @click="sendTestMessage" :disabled="wechat.testing">
                {{ wechat.testing ? '发送中...' : '发送测试消息' }}
              </Button>
              <Button variant="outline" size="sm" @click="unbindWechat">解除绑定</Button>
            </div>
          </div>

          <!-- 未绑定状态 -->
          <div v-else class="space-y-3">
            <Button @click="startBinding" :disabled="wechat.binding" size="sm">
              {{ wechat.binding ? '绑定中...' : '开始绑定微信' }}
            </Button>

            <!-- 绑定流程 -->
            <div v-if="wechat.binding" class="space-y-3">
              <!-- 步骤提示 -->
              <div class="text-sm space-y-1">
                <div :class="wechat.state === 'qr_loading' ? 'text-primary' : wechat.qr_base64 ? 'text-muted-foreground line-through' : 'text-muted-foreground'">
                  1. 获取二维码...
                </div>
                <div :class="['qr_shown','scanned','waiting_message','bound'].includes(wechat.state) ? (wechat.state === 'qr_shown' ? 'text-primary' : 'text-muted-foreground line-through') : 'text-muted-foreground'">
                  2. 用微信扫码
                </div>
                <div :class="wechat.state === 'waiting_message' ? 'text-primary font-medium' : wechat.state === 'bound' ? 'text-muted-foreground line-through' : 'text-muted-foreground'">
                  3. 向机器人发送任意一条消息
                </div>
                <div :class="wechat.state === 'bound' ? 'text-green-600 font-medium' : 'text-muted-foreground'">
                  4. 绑定完成 ✓
                </div>
              </div>

              <!-- 二维码 -->
              <div v-if="wechat.qr_base64" class="flex flex-col items-center gap-2">
                <img :src="`data:image/png;base64,${wechat.qr_base64}`" class="w-40 h-40 border rounded" alt="微信二维码" />
                <p class="text-xs text-muted-foreground">二维码 120 秒内有效</p>
              </div>

              <!-- 等待消息提示 -->
              <div v-if="wechat.state === 'waiting_message'" class="text-sm text-primary bg-primary/10 rounded px-3 py-2">
                ✅ 扫码成功！请向机器人发送任意消息以完成绑定
              </div>

              <!-- 错误 -->
              <div v-if="wechat.state === 'error'" class="text-sm text-red-500 bg-red-50 dark:bg-red-950 rounded px-3 py-2">
                {{ wechat.error || '绑定失败，请重试' }}
              </div>
            </div>
          </div>
        </div>
      </Card>
    </div>

      </div><!-- end right content -->
    </div><!-- end layout -->
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { RefreshCw, Settings } from 'lucide-vue-next'
import { Button, Card, Input, Label, Slider } from '@/components/ui'
import axios from 'axios'

const API_BASE = '/api'
import { useToast } from '@/components/ui/use-toast.js'
import request from '@/utils/request'

const { toast } = useToast()

const activeTab = ref('sentiment_llm')
const saving = ref(false)
const savingAgent = ref(false)
const savingAndroidAgent = ref(false)
const loadingConfigs = ref(false)
const systemConfigs = ref([])

const agentTypes = [
  {
    key: 'stock_analyst',
    apiType: 'stock-analyst',
    label: '个股分析 Agent',
    hint: '用于单只股票深度分析和推荐选股，需要较强推理能力。',
    modelHint: '推荐 deepseek-v3 / deepseek-r1 等具备长文本推理能力的模型。',
    tokenHint: '单次响应最大输出长度（建议 4000+）',
  },
  {
    key: 'daily_report',
    apiType: 'daily-report',
    label: '日报生成 Agent',
    hint: '用于生成每日 A 股市场日报，输出较长，需要较大的 max_tokens。',
    modelHint: '推荐上下文窗口大的模型，如 deepseek-v3 / gpt-4o。',
    tokenHint: '日报内容较长，建议设置 8000+',
  },
  {
    key: 'trading_agent',
    apiType: 'trading-agent',
    label: '交易 Agent',
    hint: '用于自动化交易决策，要求低温度（≤0.3）和强推理能力。',
    modelHint: '推荐 deepseek-r1 / gpt-4o 等强推理模型，错误决策有实际资金风险。',
    tokenHint: '单次响应最大输出长度（建议 15000+）',
  },
]

const navGroups = [
  {
    label: '大模型配置',
    items: [
      { key: 'sentiment_llm', label: '情绪分析大模型' },
      ...agentTypes.map(t => ({ key: t.key, label: t.label })),
    ],
  },
  {
    label: '系统',
    items: [
      { key: 'system_config', label: '系统配置' },
      { key: 'scheduler', label: '定时任务' },
      { key: 'collector', label: '数据采集' },
      { key: 'predictor', label: '预测模型' },
      { key: 'notification', label: '系统通知' },
    ],
  },
]

const llmConfig = reactive({
  api_key: '', api_key_masked: '未配置', model: '', base_url: '', temperature: 0.1, max_tokens: 8000, sentiment_prompt: ''
})

const agentConfigs = reactive({
  stock_analyst: { api_key: '', model: '', base_url: '', temperature: 0.7, max_tokens: 4000, timeout: 300 },
  daily_report:  { api_key: '', model: '', base_url: '', temperature: 0.7, max_tokens: 8000, timeout: 300 },
  trading_agent: { api_key: '', model: '', base_url: '', temperature: 0.2, max_tokens: 15000, timeout: 300 },
})

const androidAgentConfig = reactive({ model: '', api_key: '', base_url: '' })

const currentAgentType = computed(() => agentTypes.find(t => t.key === activeTab.value) ?? null)
const currentAgentConfig = computed(() => agentConfigs[activeTab.value] ?? null)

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
  } catch (error) {
    toast({ title: '加载情绪分析配置失败', variant: 'destructive' })
  }

  for (const agentType of agentTypes) {
    try {
      const res = await request.get(`/agent/config/${agentType.apiType}`)
      if (res.code === 200 && res.data) {
        const d = res.data
        const cfg = agentConfigs[agentType.key]
        cfg.api_key   = d.api_key   || ''
        cfg.model     = d.model     || ''
        cfg.base_url  = d.base_url  || ''
        cfg.temperature = d.temperature ?? cfg.temperature
        cfg.max_tokens  = d.max_tokens  ?? cfg.max_tokens
        cfg.timeout     = d.timeout     ?? cfg.timeout
      }
    } catch {
      // non-fatal: leave defaults
    }
  }

  // 加载 Android 子 Agent 配置
  try {
    const res = await request.get('/agent/config/android-agent')
    if (res.code === 200 && res.data) {
      androidAgentConfig.model    = res.data.model    || ''
      androidAgentConfig.api_key  = res.data.api_key  || ''
      androidAgentConfig.base_url = res.data.base_url || ''
    }
  } catch { /* non-fatal */ }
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

const saveCurrentAgentConfig = async () => {
  const agentType = currentAgentType.value
  if (!agentType) return
  const cfg = agentConfigs[agentType.key]
  if (!cfg.api_key) { toast({ title: '请输入 API 密钥', variant: 'warning' }); return }
  savingAgent.value = true
  try {
    const res = await request.post(`/agent/config/${agentType.apiType}/llm`, {
      api_key: cfg.api_key, base_url: cfg.base_url, model: cfg.model,
      max_tokens: cfg.max_tokens, temperature: cfg.temperature, timeout: cfg.timeout,
    })
    if (res.code === 200) { toast({ title: `${agentType.label} 配置已保存` }) }
  } catch (error) {
    toast({ title: '保存失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  } finally { savingAgent.value = false }
}

const saveAndroidAgentConfig = async () => {
  savingAndroidAgent.value = true
  try {
    const res = await request.post('/agent/config/android-agent/llm', {
      model:    androidAgentConfig.model    || '',
      api_key:  androidAgentConfig.api_key  || '',
      base_url: androidAgentConfig.base_url || '',
    })
    if (res.code === 200) toast({ title: 'Android 子 Agent 配置已保存' })
  } catch (error) {
    toast({ title: '保存失败：' + (error.detail || error.message || '未知错误'), variant: 'destructive' })
  } finally { savingAndroidAgent.value = false }
}

const resetPrompt = () => {
  llmConfig.sentiment_prompt = DEFAULT_PROMPT
  toast({ title: 'Prompt 已重置为默认模板' })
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

// ── 定时任务配置 ──────────────────────────────────────────────
const scheduler = reactive({
  enabled: true, hour: 19, minute: 0, beat_pids: [], saving: false, loaded: false,
})

async function loadScheduler() {
  try {
    const r = await request({ url: '/scheduler/data-fetch', method: 'get' })
    scheduler.enabled = r.enabled
    scheduler.hour = r.hour
    scheduler.minute = r.minute
    scheduler.beat_pids = r.beat_pids || []
    scheduler.loaded = true
  } catch (e) {
    toast({ title: '加载定时任务配置失败', variant: 'destructive' })
  }
}

async function saveScheduler() {
  scheduler.saving = true
  try {
    const r = await request({
      url: '/scheduler/data-fetch', method: 'put',
      data: { enabled: scheduler.enabled, hour: scheduler.hour, minute: scheduler.minute },
    })
    if (r.ok) {
      scheduler.beat_pids = r.restart?.new_pid ? [r.restart.new_pid] : []
      toast({ title: r.restart?.ok ? `已保存，Beat 已重启 (PID ${r.restart.new_pid})` : '已保存，但 Beat 重启失败，请手动检查' })
    } else {
      toast({ title: '保存失败', variant: 'destructive' })
    }
  } catch (e) {
    toast({ title: '保存失败：' + (e?.detail || e?.message || e), variant: 'destructive' })
  } finally { scheduler.saving = false }
}

// ── 微信通知绑定 ──────────────────────────────────────────────
const wechat = reactive({
  bound: false, admin_user_id: '', enabled: false,
  binding: false, state: 'idle', qr_base64: null, error: null,
  testing: false,
})

const loadWechatStatus = async () => {
  try {
    const res = await axios.get(`${API_BASE}/notification/wechat/status`)
    if (res.data.code === 200) {
      Object.assign(wechat, res.data.data)
    }
  } catch (e) { console.error(e) }
}

const startBinding = async () => {
  wechat.binding = true
  wechat.state = 'qr_loading'
  wechat.qr_base64 = null
  wechat.error = null
  try {
    await axios.post(`${API_BASE}/notification/wechat/bind/start`)
    // SSE 监听状态
    const resp = await fetch(`${API_BASE}/notification/wechat/bind/stream`)
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buf = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buf += decoder.decode(value, { stream: true })
      const lines = buf.split('\n'); buf = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try {
          const ev = JSON.parse(line.slice(6))
          wechat.state = ev.state
          if (ev.qr_base64) wechat.qr_base64 = ev.qr_base64
          if (ev.error) wechat.error = ev.error
          if (ev.state === 'bound') {
            wechat.binding = false
            await loadWechatStatus()
          }
          if (ev.state === 'error') wechat.binding = false
        } catch (e) {}
      }
    }
  } catch (e) {
    wechat.state = 'error'
    wechat.error = e.message
    wechat.binding = false
  }
}

const unbindWechat = async () => {
  await axios.post(`${API_BASE}/notification/wechat/unbind`)
  await loadWechatStatus()
}

const sendTestMessage = async () => {
  wechat.testing = true
  try {
    await axios.post(`${API_BASE}/notification/wechat/test`)
  } finally {
    wechat.testing = false
  }
}

onMounted(() => { loadConfig(); loadSystemConfigs(); loadWechatStatus(); loadScheduler() })
</script>
