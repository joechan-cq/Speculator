<template>
  <div class="p-6 max-w-7xl mx-auto space-y-6">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <h1 class="text-lg font-semibold">行情数据管理（K 线 + 估值 + 大宗）</h1>
      <div class="flex items-center gap-3">
        <Badge v-if="combined?.state === 'running'" variant="default">更新中</Badge>
        <Badge v-else-if="combined?.state === 'done'" variant="secondary">完成</Badge>
        <Button @click="triggerUpdate" :disabled="combined?.state === 'running'">
          <RefreshCw class="w-4 h-4 mr-1" :class="combined?.state === 'running' ? 'animate-spin' : ''" />
          {{ combined?.state === 'running' ? '更新中...' : '触发统一更新' }}
        </Button>
      </div>
    </div>

    <!-- 统一进度概览 -->
    <Card v-if="combined && combined.state !== 'idle'">
      <div class="p-4 space-y-3">
        <div class="flex justify-between items-center text-sm">
          <span class="font-medium">
            统一行情更新 · {{ combined.state === 'running' ? '运行中' : '已完成' }}
          </span>
          <span v-if="combined.elapsed_sec !== undefined" class="text-xs text-muted-foreground">
            总耗时 {{ formatSec(combined.elapsed_sec) }}
          </span>
        </div>
        <!-- 三步状态 -->
        <div class="grid grid-cols-3 gap-2">
          <div v-for="step in ['kline', 'valuation', 'block_trade']" :key="step"
            :class="['border rounded-md p-2 text-xs',
              stepStatus(step) === 'ok' ? 'border-green-500/50 bg-green-500/5' :
              stepStatus(step) === 'failed' || stepStatus(step) === 'locked' ? 'border-red-500/50 bg-red-500/5' :
              stepStatus(step) === 'running' ? 'border-primary bg-primary/5' : 'border-muted']">
            <div class="font-medium">{{ stepLabel(step) }}</div>
            <div class="text-muted-foreground">
              {{ stepStatus(step) || '待运行' }}
              <template v-if="step === 'kline' && sub?.kline?.state === 'running'">
                · {{ sub.kline.processed }}/{{ sub.kline.total }} ({{ (sub.kline.percent || 0).toFixed(1) }}%)
              </template>
              <template v-else-if="step === 'valuation' && sub?.valuation?.state === 'running'">
                · {{ sub.valuation.processed }}/{{ sub.valuation.total }} ({{ (sub.valuation.percent || 0).toFixed(1) }}%)
              </template>
            </div>
          </div>
        </div>
        <!-- 当前步骤详细进度 -->
        <div v-if="combined.state === 'running' && combined.current_step && currentSubProgress" class="pt-2 border-t space-y-2">
          <div class="flex justify-between text-xs">
            <span class="text-muted-foreground">
              当前：{{ stepLabel(combined.current_step) }}
              <template v-if="currentSubProgress.current_symbol"> · {{ currentSubProgress.current_symbol }}</template>
              <template v-if="currentSubProgress.current_date"> · {{ currentSubProgress.current_date }}</template>
            </span>
            <span class="font-mono">{{ (currentSubProgress.percent || 0).toFixed(1) }}%</span>
          </div>
          <div class="h-2 bg-muted rounded-full overflow-hidden">
            <div class="h-full bg-primary transition-all duration-500"
              :style="{ width: (currentSubProgress.percent || 0) + '%' }"></div>
          </div>
          <div class="text-xs text-muted-foreground flex gap-4">
            <span v-if="currentSubProgress.counts">
              ok {{ currentSubProgress.counts.ok || 0 }} · skip {{ currentSubProgress.counts.skip || 0 }} · fail {{ currentSubProgress.counts.fail || 0 }}
            </span>
            <span v-if="currentSubProgress.eta_sec !== undefined && currentSubProgress.eta_sec !== null">
              剩余 {{ formatSec(currentSubProgress.eta_sec) }}
            </span>
          </div>
        </div>
      </div>
    </Card>

    <!-- Stock list + search -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <Card class="lg:col-span-1">
        <div class="p-4 space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-medium">已抓取股票 ({{ stocks.length }}{{ truncated ? '+' : '' }})</h2>
            <Button variant="ghost" size="sm" @click="loadStocks">
              <RefreshCw class="w-3 h-3" />
            </Button>
          </div>
          <Input
            v-model="search"
            placeholder="按代码或名称搜索"
            @input="onSearchDebounced"
          />
          <div class="h-[500px] overflow-y-auto border rounded-md divide-y">
            <button
              v-for="s in stocks"
              :key="s.symbol"
              @click="selectStock(s.symbol)"
              :class="[
                'w-full text-left px-3 py-2 hover:bg-muted transition-colors flex justify-between items-center',
                selected === s.symbol ? 'bg-primary/10 border-l-2 border-primary' : ''
              ]"
            >
              <span class="font-mono text-sm">{{ s.symbol }}</span>
              <span class="text-xs text-muted-foreground truncate ml-2">{{ s.name || '-' }}</span>
            </button>
            <div v-if="stocks.length === 0" class="p-6 text-center text-sm text-muted-foreground">
              暂无数据，请先触发更新
            </div>
          </div>
        </div>
      </Card>

      <!-- 右侧：估值+大宗概览 + K 线 -->
      <div class="lg:col-span-2 space-y-4">
        <!-- 估值 + 大宗 概览 -->
        <div v-if="selected" class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <!-- 估值卡 -->
          <Card>
            <div class="p-4 space-y-2">
              <div class="flex items-center justify-between">
                <h3 class="text-sm font-medium">估值</h3>
                <Badge v-if="valuation?.pe_percentile_36m?.percentile != null"
                  :variant="valuation.pe_percentile_36m.percentile < 20 ? 'default' : 'secondary'">
                  3 年分位 {{ valuation.pe_percentile_36m.percentile.toFixed(1) }}%
                </Badge>
              </div>
              <div v-if="valuation" class="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
                <div class="text-muted-foreground">PE(TTM)</div>
                <div class="font-mono">{{ fmt(valuation.latest?.pe_ttm) }}</div>
                <div class="text-muted-foreground">PB</div>
                <div class="font-mono">{{ fmt(valuation.latest?.pb) }}</div>
                <div class="text-muted-foreground">PS</div>
                <div class="font-mono">{{ fmt(valuation.latest?.ps) }}</div>
                <div class="text-muted-foreground">股息率</div>
                <div class="font-mono">{{ fmt(valuation.latest?.dv_ratio) }}%</div>
                <div class="text-muted-foreground">总市值</div>
                <div class="font-mono">{{ fmtMv(valuation.latest?.total_mv) }}</div>
                <div class="text-muted-foreground">流通市值</div>
                <div class="font-mono">{{ fmtMv(valuation.latest?.circ_mv) }}</div>
                <div class="text-muted-foreground">换手率</div>
                <div class="font-mono">{{ fmt(valuation.latest?.turnover_rate) }}%</div>
                <div class="text-muted-foreground">历史样本</div>
                <div class="font-mono">{{ valuation.history_count }} 条</div>
              </div>
              <div v-else class="text-xs text-muted-foreground py-4 text-center">
                {{ valuationError || '加载中...' }}
              </div>
            </div>
          </Card>

          <!-- 大宗卡 -->
          <Card>
            <div class="p-4 space-y-2">
              <div class="flex items-center justify-between">
                <h3 class="text-sm font-medium">大宗交易（近一月）</h3>
                <Badge v-if="blockTrade?.on_board === false" variant="outline">未上榜</Badge>
                <Badge v-else-if="blockTrade?.data" variant="secondary">
                  {{ blockTrade.data['上榜次数-总计'] || blockTrade.data.total_count || '?' }} 次
                </Badge>
              </div>
              <div v-if="blockTrade?.on_board && blockTrade.data" class="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
                <div class="text-muted-foreground">溢价次数</div>
                <div class="font-mono">{{ blockTrade.data['上榜次数-溢价'] ?? '-' }}</div>
                <div class="text-muted-foreground">折价次数</div>
                <div class="font-mono">{{ blockTrade.data['上榜次数-折价'] ?? '-' }}</div>
                <div class="text-muted-foreground">折溢率</div>
                <div class="font-mono">{{ fmt(blockTrade.data['折溢率']) }}%</div>
                <div class="text-muted-foreground">总成交额</div>
                <div class="font-mono">{{ fmt(blockTrade.data['总成交额']) }}万</div>
                <div class="text-muted-foreground">后 10 日</div>
                <div class="font-mono">{{ fmt(blockTrade.data['上榜日后平均涨跌幅-10日']) }}%</div>
                <div class="text-muted-foreground">后 20 日</div>
                <div class="font-mono">{{ fmt(blockTrade.data['上榜日后平均涨跌幅-20日']) }}%</div>
              </div>
              <div v-else-if="blockTrade?.on_board === false" class="text-xs text-muted-foreground py-4 text-center">
                近一月未进入大宗活跃榜
              </div>
              <div v-else class="text-xs text-muted-foreground py-4 text-center">
                {{ blockTradeError || '加载中...' }}
              </div>
            </div>
          </Card>
        </div>

        <!-- K 线图 -->
        <Card>
          <div class="p-4 space-y-3">
            <div class="flex items-center justify-between">
              <h2 class="text-sm font-medium">
                {{ selected ? `${selected} - K 线` : '选择股票查看 K 线' }}
              </h2>
              <div class="flex items-center gap-2" v-if="selected">
                <Label class="text-xs">天数</Label>
                <select
                  v-model.number="klineDays"
                  @change="selectStock(selected)"
                  class="h-8 px-2 text-sm border rounded"
                >
                  <option :value="10">10</option>
                  <option :value="20">20</option>
                  <option :value="30">30</option>
                  <option :value="60">60</option>
                </select>
              </div>
            </div>
            <div ref="chartRef" class="w-full h-[500px]"></div>
            <div v-if="!selected" class="h-[500px] flex items-center justify-center text-muted-foreground text-sm">
              点击左侧股票查看
            </div>
          </div>
        </Card>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import { Button, Badge, Card, Input, Label } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import * as echarts from 'echarts'
import {
  triggerKlineUpdate,
  getKlineProgress,
  listKlineStocks,
  getKlineBySymbol,
  getValuationBySymbol,
  getBlockTradeBySymbol,
} from '@/api/kline'

const { toast } = useToast()

const combined = ref(null)
const sub = ref(null)
const stocks = ref([])
const truncated = ref(false)
const search = ref('')
const selected = ref('')
const klineDays = ref(30)
const chartRef = ref(null)
const valuation = ref(null)
const valuationError = ref('')
const blockTrade = ref(null)
const blockTradeError = ref('')

const fmt = (v) => {
  if (v === null || v === undefined || v === '') return '-'
  const n = typeof v === 'number' ? v : parseFloat(v)
  if (isNaN(n)) return '-'
  return n.toFixed(2)
}

const fmtMv = (v) => {
  if (v === null || v === undefined || v === '') return '-'
  const n = typeof v === 'number' ? v : parseFloat(v)
  if (isNaN(n)) return '-'
  // tushare total_mv/circ_mv 单位万元
  if (n >= 10000) return (n / 10000).toFixed(2) + ' 亿'
  return n.toFixed(0) + ' 万'
}

let chartInstance = null
let pollTimer = null
let searchTimer = null

const stepLabel = (step) => ({
  kline: 'K 线',
  valuation: '估值',
  block_trade: '大宗',
}[step] || step)

const stepStatus = (step) => {
  const s = combined.value?.step_statuses?.[step]
  if (s) return s
  if (combined.value?.current_step === step && combined.value?.state === 'running') return 'running'
  return null
}

const currentSubProgress = computed(() => {
  const step = combined.value?.current_step
  return step ? sub.value?.[step] : null
})

const triggerUpdate = async () => {
  try {
    const r = await triggerKlineUpdate()
    toast({ title: r.started ? '已启动' : '已在运行', description: r.message })
    await loadProgress()
    ensurePolling()
  } catch (e) {
    toast({ title: '启动失败', description: e.message, variant: 'destructive' })
  }
}

const loadProgress = async () => {
  try {
    const r = await getKlineProgress()
    combined.value = r.combined || null
    sub.value = r.sub || null
  } catch (e) {
    // 静默
  }
}

const loadStocks = async () => {
  try {
    const r = await listKlineStocks(search.value, 500)
    stocks.value = r.stocks
    truncated.value = r.truncated || false
  } catch (e) {
    toast({ title: '查询失败', description: e.message, variant: 'destructive' })
  }
}

const onSearchDebounced = () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(loadStocks, 300)
}

const selectStock = async (sym) => {
  selected.value = sym
  // 清空旧数据
  valuation.value = null
  valuationError.value = ''
  blockTrade.value = null
  blockTradeError.value = ''

  // 并发拉三类数据
  const [klineRes, valRes, blkRes] = await Promise.allSettled([
    getKlineBySymbol(sym, klineDays.value),
    getValuationBySymbol(sym),
    getBlockTradeBySymbol(sym),
  ])

  if (klineRes.status === 'fulfilled') {
    await nextTick()
    renderChart(klineRes.value.data, sym)
  } else {
    toast({ title: 'K 线读取失败', description: klineRes.reason?.message, variant: 'destructive' })
  }

  if (valRes.status === 'fulfilled') {
    valuation.value = valRes.value
  } else {
    valuationError.value = valRes.reason?.response?.data?.detail || '无估值数据'
  }

  if (blkRes.status === 'fulfilled') {
    blockTrade.value = blkRes.value
  } else {
    blockTradeError.value = blkRes.reason?.response?.data?.detail || '无大宗数据'
  }
}

const renderChart = (data, sym) => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  const dates = data.map(d => d.trade_date)
  // ECharts candlestick: [open, close, low, high]
  const ohlc = data.map(d => [d.open, d.close, d.low, d.high])
  const volumes = data.map(d => d.volume)
  chartInstance.setOption({
    title: { text: sym, left: 'left', textStyle: { fontSize: 12 } },
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    legend: { data: ['K 线', '成交量'], top: 0, right: 10 },
    grid: [
      { left: 50, right: 20, top: 40, height: '60%' },
      { left: 50, right: 20, top: '75%', height: '15%' },
    ],
    xAxis: [
      { type: 'category', data: dates, boundaryGap: false, axisLabel: { fontSize: 10 } },
      { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false } },
    ],
    yAxis: [
      { scale: true, splitLine: { show: true } },
      { scale: true, gridIndex: 1, splitNumber: 2, axisLabel: { fontSize: 10 } },
    ],
    series: [
      {
        name: 'K 线',
        type: 'candlestick',
        data: ohlc,
        itemStyle: { color: '#ef4444', color0: '#10b981', borderColor: '#ef4444', borderColor0: '#10b981' },
      },
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumes,
        itemStyle: { color: '#94a3b8' },
      },
    ],
  }, true)
}

const ensurePolling = () => {
  if (pollTimer) return
  pollTimer = setInterval(async () => {
    await loadProgress()
    if (combined.value?.state !== 'running') {
      clearInterval(pollTimer)
      pollTimer = null
      // 跑完刷新股票列表
      loadStocks()
    }
  }, 3000)
}

const formatSec = (s) => {
  if (s === null || s === undefined) return '-'
  if (s < 60) return `${s.toFixed(0)} 秒`
  if (s < 3600) return `${(s / 60).toFixed(1)} 分`
  return `${(s / 3600).toFixed(2)} 小时`
}

onMounted(async () => {
  await loadProgress()
  await loadStocks()
  if (combined.value?.state === 'running') ensurePolling()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  if (chartInstance) chartInstance.dispose()
  window.removeEventListener('resize', handleResize)
})

const handleResize = () => {
  if (chartInstance) chartInstance.resize()
}
</script>
