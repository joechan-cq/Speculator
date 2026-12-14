<template>
  <div class="p-6 space-y-4">
    <!-- Header -->
    <div class="flex items-center gap-3">
      <h1 class="text-lg font-semibold">网格选股</h1>
      <Badge variant="secondary">震荡股筛选 + 一键生成参数</Badge>
    </div>

    <!-- Input form -->
    <Card>
      <div class="p-4 space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 items-end">
          <div class="space-y-1.5">
            <Label>资金规模（元）</Label>
            <input
              type="number"
              v-model.number="form.capital"
              min="10000"
              step="10000"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            />
          </div>
          <div class="space-y-1.5">
            <Label>年内 high/low 比值上限</Label>
            <input
              type="number"
              v-model.number="form.max_range_ratio"
              min="1.05" max="2.0" step="0.05"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            />
            <div class="text-xs text-muted-foreground">越小越紧，1.30 对应年内振幅 ≤ 30%</div>
          </div>
          <div class="space-y-1.5">
            <Label>30 日累计涨跌上限（%）</Label>
            <input
              type="number"
              v-model.number="form.max_30d_move"
              min="10" max="40" step="1"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            />
            <div class="text-xs text-muted-foreground">任何 30 日窗口不得超出此幅度</div>
          </div>
          <div class="space-y-1.5">
            <Label>日内振幅阈值（%）</Label>
            <input
              type="number"
              v-model.number="form.daily_amp_threshold_pct"
              min="1" max="10" step="0.5"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            />
            <div class="text-xs text-muted-foreground">每日 (高-低)/开盘 ≥ 此值视为"够波动"</div>
          </div>
          <div class="space-y-1.5">
            <Label>振幅命中率下限</Label>
            <input
              type="number"
              v-model.number="form.min_daily_amp_hit_ratio"
              min="0" max="1" step="0.05"
              class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring"
            />
            <div class="text-xs text-muted-foreground">近 30 日有多少比例的日子满足阈值</div>
          </div>
          <div class="space-y-1.5">
            <Label>过滤选项</Label>
            <div class="flex flex-col gap-1.5">
              <div class="flex items-center gap-2 h-6">
                <input
                  type="checkbox"
                  id="exclude_bear"
                  v-model="form.exclude_bear"
                  class="w-4 h-4 rounded border-input"
                />
                <label for="exclude_bear" class="text-xs cursor-pointer select-none">排除熊市期</label>
              </div>
              <div class="flex items-center gap-2 h-6">
                <input
                  type="checkbox"
                  id="exclude_ann"
                  v-model="form.exclude_announcement_risk"
                  class="w-4 h-4 rounded border-input"
                />
                <label for="exclude_ann" class="text-xs cursor-pointer select-none" title="剔除近期有减持/业绩预减/立案等重大事件的股票">公告反向过滤</label>
              </div>
            </div>
          </div>
        </div>
        <!-- Buttons in their own row, right aligned -->
        <div class="flex justify-end gap-2 border-t pt-3">
          <Button
            @click="handleSearch(true)"
            :disabled="loading"
            variant="outline"
            size="lg"
            title="强制重算（不用缓存）"
          >
            <RefreshCw class="w-4 h-4" :class="loading && 'animate-spin'" />
          </Button>
          <Button @click="handleSearch(false)" :disabled="loading" size="lg" class="min-w-[160px]">
            <Loader2 v-if="loading" class="w-4 h-4 mr-1 animate-spin" />
            <Search v-else class="w-4 h-4 mr-1" />
            {{ loading ? '筛选中...' : '开始筛选' }}
          </Button>
        </div>
      </div>
    </Card>

    <!-- Status -->
    <div v-if="meta.fromCache !== undefined" class="text-xs text-muted-foreground flex items-center gap-2">
      <Clock class="w-3 h-3" />
      <span>共 {{ candidates.length }} 只候选</span>
      <span v-if="meta.fromCache">· 来自缓存 ({{ cacheAge }} 前)</span>
      <span v-else>· 刚刚计算</span>
    </div>

    <!-- Results table -->
    <Card v-if="candidates.length > 0">
      <div class="p-0 overflow-x-auto">
        <table class="min-w-full text-sm">
          <thead class="bg-muted/50 text-xs text-muted-foreground">
            <tr>
              <th class="px-3 py-2 text-left">#</th>
              <th class="px-3 py-2 text-left">代码/名称</th>
              <th class="px-3 py-2 text-left">行业</th>
              <th class="px-3 py-2 text-right">实时价</th>
              <th class="px-3 py-2 text-right">1手(元)</th>
              <th class="px-3 py-2 text-center">底仓/格数</th>
              <th class="px-3 py-2 text-center">适配度</th>
              <th class="px-3 py-2 text-right">1Y 累计</th>
              <th class="px-3 py-2 text-right">60D</th>
              <th class="px-3 py-2 text-right">30D ±</th>
              <th class="px-3 py-2 text-right">range</th>
              <th class="px-3 py-2 text-right" title="近30日日均振幅">振幅均值</th>
              <th class="px-3 py-2 text-right" title="近30日有多少比例的日子满足阈值">命中率</th>
              <th class="px-3 py-2 text-right">成交(亿)</th>
              <th class="px-3 py-2 text-right">得分</th>
              <th class="px-3 py-2 text-center">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(c, idx) in candidates"
              :key="c.symbol"
              class="border-t hover:bg-muted/30 transition-colors"
            >
              <td class="px-3 py-2 text-muted-foreground">{{ idx + 1 }}</td>
              <td class="px-3 py-2">
                <div class="font-mono text-xs">{{ c.symbol }}</div>
                <div class="text-xs">{{ c.name }}</div>
              </td>
              <td class="px-3 py-2 text-xs text-muted-foreground">{{ c.industry || '-' }}</td>
              <td class="px-3 py-2 text-right font-mono">
                {{ c.real_price?.toFixed(2) ?? '—' }}
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs">
                {{ c.lot_yuan?.toFixed(0) ?? '—' }}
              </td>
              <td class="px-3 py-2 text-center text-xs">
                {{ c.base_lots ?? '-' }} / {{ c.ammo_grids ?? '-' }}
              </td>
              <td class="px-3 py-2 text-center">
                <Badge :variant="feasibilityVariant(c.feasibility)" class="text-xs">
                  {{ feasibilityLabel(c.feasibility) }}
                </Badge>
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs" :class="pctClass(c.cum_1y_pct)">
                {{ formatPct(c.cum_1y_pct) }}
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs" :class="pctClass(c.cum_60d_pct)">
                {{ formatPct(c.cum_60d_pct) }}
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs text-muted-foreground">
                +{{ c.max_30d_up.toFixed(1) }}/{{ c.max_30d_down.toFixed(1) }}
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs">{{ c.range_ratio_1y.toFixed(3) }}</td>
              <td class="px-3 py-2 text-right font-mono text-xs">{{ (c.daily_amp_mean_30d ?? 0).toFixed(2) }}%</td>
              <td class="px-3 py-2 text-right font-mono text-xs" :class="hitRatioClass(c.daily_amp_hit_ratio_30d)">
                {{ ((c.daily_amp_hit_ratio_30d ?? 0) * 100).toFixed(0) }}%
              </td>
              <td class="px-3 py-2 text-right font-mono text-xs">{{ c.avg_amount_yi.toFixed(2) }}</td>
              <td class="px-3 py-2 text-right font-mono text-xs">{{ c.osc_score.toFixed(2) }}</td>
              <td class="px-3 py-2 text-center">
                <Button
                  size="sm"
                  variant="outline"
                  @click="openParamsDialog(c)"
                  :disabled="!c.real_price || c.feasibility !== 'good'"
                >
                  参数
                </Button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </Card>

    <div v-if="!loading && lastError" class="text-center text-sm text-red-500 py-4">
      请求失败：{{ lastError }}
    </div>
    <div v-else-if="!loading && candidates.length === 0 && searched" class="text-center text-sm text-muted-foreground py-8">
      没有符合条件的候选股。试试放宽 range 上限（调到 1.35-1.40）或 30 日上限（调到 25-30%）。
    </div>

    <!-- Grid params dialog -->
    <Dialog v-model="paramsDialogOpen">
      <DialogContent class="max-w-3xl">
        <DialogHeader>
          <DialogTitle>
            {{ selectedSymbol }} 网格参数
            <span v-if="selectedName" class="text-sm text-muted-foreground font-normal ml-2">{{ selectedName }}</span>
          </DialogTitle>
        </DialogHeader>
        <div v-if="paramsLoading" class="py-8 text-center text-sm text-muted-foreground">
          正在生成参数...
        </div>
        <div v-else-if="gridParams?.error" class="py-8 text-center text-sm text-red-500">
          实时价拉取失败，请稍后重试
        </div>
        <div v-else-if="gridParams" class="space-y-3 text-sm">
          <div class="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">初始基准价</div>
              <div class="text-base font-mono">{{ gridParams.base_price }}</div>
            </div>
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">价格区间</div>
              <div class="text-base font-mono">{{ gridParams.price_lower }} ~ {{ gridParams.price_upper }}</div>
            </div>
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">每笔委托</div>
              <div class="text-base font-mono">{{ gridParams.shares_per_order }} 股</div>
            </div>
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">最小底仓</div>
              <div class="text-base font-mono">{{ gridParams.min_base_shares }} 股</div>
            </div>
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">最大持仓</div>
              <div class="text-base font-mono">{{ gridParams.max_total_shares }} 股</div>
            </div>
            <div class="rounded border p-2">
              <div class="text-xs text-muted-foreground">单格净利润</div>
              <div class="text-base font-mono text-green-600">{{ gridParams.est_net_per_round_yuan.toFixed(2) }} 元</div>
            </div>
          </div>

          <div class="rounded border p-3 space-y-2">
            <div class="text-xs font-medium">开关</div>
            <div class="grid grid-cols-2 gap-2 text-xs">
              <div>涨跌类型: <span class="font-mono">按百分比</span></div>
              <div>每上涨/下跌: <span class="font-mono">{{ (gridParams.grid_pct*100).toFixed(1) }}%</span></div>
              <div>对称网格: <span class="font-mono text-green-600">✅ 选中</span></div>
              <div>基准价按成交价更新: <span class="font-mono text-red-500">❌ 关闭</span></div>
              <div>回落卖出: <span class="font-mono text-red-500">❌ 关闭</span></div>
              <div>反弹买入: <span class="font-mono text-red-500">❌ 关闭</span></div>
            </div>
          </div>

          <div class="rounded border p-3 space-y-2 text-xs">
            <div class="font-medium">资金使用（预估）</div>
            <div class="grid grid-cols-3 gap-2">
              <div>底仓: {{ gridParams.est_initial_base_cost?.toFixed(0) }} 元</div>
              <div>弹药上限: {{ gridParams.est_ammo_max_cost?.toFixed(0) }} 元</div>
              <div>现金机动: {{ gridParams.est_cash_reserve?.toFixed(0) }} 元</div>
            </div>
          </div>

          <div class="rounded border p-3">
            <div class="text-xs font-medium mb-2">卖出触发价 ↑（每 {{ (gridParams.grid_pct*100).toFixed(1) }}%）</div>
            <div class="font-mono text-xs flex flex-wrap gap-1">
              <span v-for="p in gridParams.sell_trigger_prices" :key="'s'+p" class="bg-green-50 px-1.5 py-0.5 rounded text-green-700">{{ p.toFixed(2) }}</span>
            </div>
          </div>
          <div class="rounded border p-3">
            <div class="text-xs font-medium mb-2">买入触发价 ↓（每 {{ (gridParams.grid_pct*100).toFixed(1) }}%）</div>
            <div class="font-mono text-xs flex flex-wrap gap-1">
              <span v-for="p in gridParams.buy_trigger_prices" :key="'b'+p" class="bg-red-50 px-1.5 py-0.5 rounded text-red-700">{{ p.toFixed(2) }}</span>
            </div>
          </div>

          <div class="text-xs text-muted-foreground flex items-start gap-1.5">
            <AlertTriangle class="w-3 h-3 mt-0.5 flex-shrink-0" />
            <span>开仓前先手动买入 {{ gridParams.min_base_shares }} 股底仓；网格参数照抄到券商 App 的"网格交易 Plus"。</span>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { Search, RefreshCw, Clock, AlertTriangle, Loader2 } from 'lucide-vue-next'
import Card from '@/components/ui/card.vue'
import Button from '@/components/ui/button.vue'
import Label from '@/components/ui/label.vue'
import Badge from '@/components/ui/badge.vue'
import Dialog from '@/components/ui/dialog.vue'
import DialogContent from '@/components/ui/dialog-content.vue'
import DialogHeader from '@/components/ui/dialog-header.vue'
import DialogTitle from '@/components/ui/dialog-title.vue'
import { getCandidates, getGridParams } from '@/api/gridScreener'
import { useToast } from '@/components/ui/use-toast.js'

const { toast } = useToast()
const toastError = (msg) => toast({ title: '错误', description: msg, variant: 'destructive' })
const toastSuccess = (msg) => toast({ title: '成功', description: msg })

const form = reactive({
  capital: 30000,
  max_range_ratio: 1.30,
  max_30d_move: 20,
  daily_amp_threshold_pct: 2.0,
  min_daily_amp_hit_ratio: 0.40,
  exclude_bear: true,
  exclude_announcement_risk: true,
})

const loading = ref(false)
const searched = ref(false)
const lastError = ref('')
const candidates = ref([])
const meta = reactive({ fromCache: undefined, cachedAt: 0 })
const paramsDialogOpen = ref(false)
const paramsLoading = ref(false)
const gridParams = ref(null)
const selectedSymbol = ref('')
const selectedName = ref('')

// Dialog 关闭时清理旧数据（防止下次弹窗闪旧值）
watch(paramsDialogOpen, (open) => {
  if (!open) {
    gridParams.value = null
    selectedSymbol.value = ''
    selectedName.value = ''
  }
})

const cacheAge = computed(() => {
  if (!meta.cachedAt) return ''
  const seconds = Math.floor((Date.now() / 1000) - meta.cachedAt)
  if (seconds < 60) return `${seconds} 秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分`
  return `${Math.floor(seconds / 3600)} 小时`
})

async function handleSearch(forceRefresh) {
  loading.value = true
  searched.value = true
  lastError.value = ''
  try {
    const res = await getCandidates({
      capital: form.capital,
      max_range_ratio: form.max_range_ratio,
      max_30d_move: form.max_30d_move,
      daily_amp_threshold_pct: form.daily_amp_threshold_pct,
      min_daily_amp_hit_ratio: form.min_daily_amp_hit_ratio,
      exclude_bear: form.exclude_bear,
      exclude_announcement_risk: form.exclude_announcement_risk,
      force_refresh: forceRefresh,
      fetch_prices: true,
      top_n: 30,
    })
    if (res.code === 200) {
      candidates.value = res.data.candidates || []
      meta.fromCache = res.data.from_cache
      meta.cachedAt = res.data.cached_at
      toastSuccess(`筛出 ${candidates.value.length} 只候选`)
    } else {
      lastError.value = res.message || '筛选失败'
      toastError(lastError.value)
    }
  } catch (err) {
    console.error(err)
    lastError.value = err.message || '请求失败'
    toastError(lastError.value)
  } finally {
    loading.value = false
  }
}

async function openParamsDialog(c) {
  selectedSymbol.value = c.symbol
  selectedName.value = c.name
  gridParams.value = null
  paramsDialogOpen.value = true
  paramsLoading.value = true
  try {
    const res = await getGridParams({
      symbol: c.symbol,
      capital: form.capital,
      real_price: c.real_price,
    })
    if (res.code === 200) {
      gridParams.value = res.data
    } else {
      gridParams.value = { error: res.message }
    }
  } catch (err) {
    console.error(err)
    gridParams.value = { error: err.message }
  } finally {
    paramsLoading.value = false
  }
}

function formatPct(v) {
  if (v === null || v === undefined) return '-'
  return (v >= 0 ? '+' : '') + v.toFixed(1) + '%'
}

function pctClass(v) {
  if (v === null || v === undefined) return ''
  if (v > 0) return 'text-green-600'
  if (v < 0) return 'text-red-500'
  return ''
}

function hitRatioClass(r) {
  if (r === null || r === undefined) return ''
  if (r >= 0.7) return 'text-green-600 font-medium'
  if (r >= 0.5) return 'text-green-500'
  if (r >= 0.3) return 'text-yellow-500'
  return 'text-muted-foreground'
}

function feasibilityVariant(f) {
  switch (f) {
    case 'good': return 'default'
    case 'marginal': return 'secondary'
    case 'too_expensive': return 'destructive'
    default: return 'outline'
  }
}

function feasibilityLabel(f) {
  switch (f) {
    case 'good': return '✓ 合适'
    case 'marginal': return '⚠ 勉强'
    case 'too_expensive': return '× 太贵'
    case 'price_unknown': return '? 待拉价'
    default: return f || '?'
  }
}
</script>
