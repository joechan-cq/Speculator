<template>
  <div class="p-6 max-w-7xl mx-auto space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-lg font-semibold">K 线预测</h1>
      <Badge variant="secondary">Kronos-small 模型</Badge>
    </div>

    <Card>
      <div class="p-4 space-y-4">
        <!-- Form -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="space-y-1.5">
            <Label>股票代码</Label>
            <Input v-model="form.stock_code" placeholder="如：600519" @keyup.enter="handlePredict" />
          </div>
          <div class="space-y-1.5">
            <Label>K 线周期</Label>
            <Select v-model="form.period" class="w-full">
              <option value="daily">日线</option>
              <option value="weekly">周线</option>
              <option value="monthly">月线</option>
            </Select>
          </div>
          <div class="space-y-1.5">
            <Label>预测天数</Label>
            <input type="number" v-model.number="form.pred_len" min="1" max="100" class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
          </div>
          <div class="flex items-end">
            <Button @click="handlePredict" :loading="predicting" class="w-full" size="lg">
              <BarChart3 class="w-4 h-4 mr-1" />
              {{ predicting ? '预测中...' : '开始预测' }}
            </Button>
          </div>
        </div>

        <!-- Advanced params -->
        <div>
          <button
            type="button"
            class="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
            @click="showAdvanced = !showAdvanced"
          >
            <ChevronDown :class="['w-4 h-4 transition-transform', showAdvanced ? 'rotate-180' : '']" />
            高级参数
          </button>
          <div v-if="showAdvanced" class="mt-3 p-4 bg-muted/30 rounded-md space-y-4">
            <div class="p-3 bg-primary/5 text-primary border border-primary/20 rounded-md text-xs space-y-1">
              <div><strong>历史天数：</strong>用于预测的历史 K 线数据量。天数越多，模型学习越充分。建议 365-730 天。</div>
              <div><strong>采样温度：</strong>控制预测结果的随机性。值越小预测越保守；值越大波动越大。默认 1.0。</div>
              <div><strong>Top P：</strong>核采样阈值。值越小预测越集中；值越大预测越多样化。默认 0.9。</div>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div class="space-y-1.5">
                <Label>历史天数</Label>
                <input type="number" v-model.number="form.lookback_days" min="30" max="1000" step="30" class="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm" />
              </div>
              <div class="space-y-1.5">
                <Label>采样温度 ({{ form.temperature.toFixed(1) }})</Label>
                <Slider v-model="form.temperature" :min="0.1" :max="2.0" :step="0.1" class="w-full" />
              </div>
              <div class="space-y-1.5">
                <Label>Top P ({{ form.top_p.toFixed(1) }})</Label>
                <Slider v-model="form.top_p" :min="0.1" :max="1.0" :step="0.1" class="w-full" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </Card>

    <!-- Result -->
    <div v-if="predictionResult" class="space-y-4">
      <Card>
        <div class="p-4">
          <h2 class="font-semibold mb-3 flex items-center gap-2">
            <BarChart3 class="w-4 h-4" />
            预测结果摘要
          </h2>
          <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div class="p-3 bg-muted/30 rounded text-center">
              <div class="text-xs text-muted-foreground">股票代码</div>
              <Badge class="mt-1">{{ predictionResult.stock_code }}</Badge>
            </div>
            <div class="p-3 bg-muted/30 rounded text-center">
              <div class="text-xs text-muted-foreground">预测时间</div>
              <div class="text-sm font-medium mt-1">{{ formatDate(predictionResult.predict_time) }}</div>
            </div>
            <div class="p-3 bg-muted/30 rounded text-center">
              <div class="text-xs text-muted-foreground">历史数据</div>
              <div class="text-sm font-medium mt-1">{{ predictionResult.lookback }} 条</div>
            </div>
            <div class="p-3 bg-muted/30 rounded text-center">
              <div class="text-xs text-muted-foreground">预测数据</div>
              <Badge variant="success" class="mt-1">{{ predictionResult.pred_len }} 条</Badge>
            </div>
          </div>
        </div>
      </Card>

      <!-- Chart and Table -->
      <div class="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Card>
          <div class="p-4">
            <div ref="chartRef" class="h-96"></div>
          </div>
        </Card>
        <Card>
          <div class="p-4 overflow-auto max-h-[450px]">
            <table class="w-full text-sm">
              <thead class="bg-muted/50 sticky top-0">
                <tr>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">日期</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">开盘</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">最高</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">最低</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">收盘</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">成交量</th>
                  <th class="px-3 py-2 text-left font-medium text-muted-foreground">类型</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in displayData" :key="row.date" class="border-t border-border hover:bg-muted/30">
                  <td class="px-3 py-1.5 text-xs">{{ row.date }}</td>
                  <td class="px-3 py-1.5 text-xs">{{ row.open }}</td>
                  <td class="px-3 py-1.5 text-xs">{{ row.high }}</td>
                  <td class="px-3 py-1.5 text-xs">{{ row.low }}</td>
                  <td class="px-3 py-1.5 text-xs">{{ row.close }}</td>
                  <td class="px-3 py-1.5 text-xs">{{ row.volume }}</td>
                  <td class="px-3 py-1.5">
                    <Badge :variant="row.is_prediction ? 'success' : 'secondary'" class="text-xs">{{ row.is_prediction ? '预测' : '历史' }}</Badge>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>

    <div v-else-if="!predicting" class="flex flex-col items-center justify-center py-16 text-muted-foreground">
      <BarChart3 class="w-16 h-16 mb-4 opacity-20" />
      <p>输入股票代码，点击"开始预测"查看预测结果</p>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick, onUnmounted } from 'vue'
import { useToast } from '@/components/ui/use-toast.js'
import { BarChart3, ChevronDown } from 'lucide-vue-next'
import { Button, Badge, Card, Input, Label, Select, Slider } from '@/components/ui'
import * as echarts from 'echarts'
import axios from 'axios'

const { toast } = useToast()
const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

const form = reactive({ stock_code: '', period: 'daily', pred_len: 30, lookback_days: 365, temperature: 1.0, top_p: 0.9 })
const predicting = ref(false)
const predictionResult = ref(null)
const showAdvanced = ref(false)
const chartRef = ref(null)
let chartInstance = null

const displayData = computed(() => {
  if (!predictionResult.value) return []
  const allData = [...predictionResult.value.historical_data, ...predictionResult.value.prediction_data]
  return allData.sort((a, b) => new Date(b.date) - new Date(a.date))
})

const handlePredict = async () => {
  if (!form.stock_code) { toast({ title: '请输入股票代码', variant: 'destructive' }); return }
  if (!/^\d{6}$/.test(form.stock_code)) { toast({ title: '股票代码格式不正确（6 位数字）', variant: 'destructive' }); return }
  predicting.value = true
  predictionResult.value = null
  try {
    const response = await axios.post(`${API_BASE}/api/predictor/predict`, { stock_code: form.stock_code, period: form.period, pred_len: form.pred_len, lookback_days: form.lookback_days, temperature: form.temperature, top_p: form.top_p, sort_order: 'asc' })
    predictionResult.value = response.data
    toast({ title: '预测完成！' })
    await nextTick()
    renderChart()
  } catch (error) {
    toast({ title: '预测失败', description: error.response?.data?.detail || error.message, variant: 'destructive' })
  } finally {
    predicting.value = false
  }
}

const renderChart = () => {
  if (!chartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(chartRef.value)
  const historicalData = predictionResult.value.historical_data.map(item => [item.open, item.close, item.low, item.high])
  const predictionDataAligned = [...historicalData.map(() => []), ...predictionResult.value.prediction_data.map(item => [item.open, item.close, item.low, item.high])]
  const chartDates = [...predictionResult.value.historical_data.map(i => i.date), ...predictionResult.value.prediction_data.map(i => i.date)]
  const splitLineIndex = historicalData.length - 1
  chartInstance.setOption({
    title: { text: `${predictionResult.value.stock_code} K 线预测`, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    legend: { data: ['历史 K 线', '预测 K 线'], top: 30 },
    grid: { left: '10%', right: '10%', bottom: '15%', top: '20%' },
    xAxis: { type: 'category', data: chartDates, axisLabel: { rotate: 45, interval: Math.max(0, Math.floor(chartDates.length / 20) - 1) } },
    yAxis: { type: 'value', scale: true, min: v => v.min > 0 ? v.min * 0.98 : v.min * 1.02, max: v => v.max > 0 ? v.max * 1.02 : v.max * 0.98 },
    dataZoom: [{ type: 'inside', start: Math.max(0, 100 - (historicalData.length + predictionResult.value.prediction_data.length) / 2), end: 100 }, { show: true, type: 'slider', top: '90%' }],
    series: [
      { name: '历史 K 线', type: 'candlestick', data: historicalData, itemStyle: { color: '#ef232a', color0: '#14b14d', borderColor: '#ef232a', borderColor0: '#14b14d' } },
      { name: '预测 K 线', type: 'candlestick', data: predictionDataAligned, itemStyle: { color: '#91cc75', color0: '#5470c6', borderColor: '#91cc75', borderColor0: '#5470c6' }, markLine: { silent: true, symbol: 'none', label: { formatter: '预测起点', position: 'start' }, data: [{ xAxis: splitLineIndex, lineStyle: { color: '#fac858', width: 2, type: 'dashed' } }] } }
    ]
  })
  const resizeObserver = new ResizeObserver(() => chartInstance && chartInstance.resize())
  resizeObserver.observe(chartRef.value)
  chartRef.value._resizeObserver = resizeObserver
}

const formatDate = (d) => { if (!d) return '-'; return new Date(d).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }

onUnmounted(() => {
  if (chartInstance) { chartInstance.dispose(); chartInstance = null }
  if (chartRef.value && chartRef.value._resizeObserver) { chartRef.value._resizeObserver.disconnect() }
})
</script>
