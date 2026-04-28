<template>
  <div class="stock-analysis-container">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span class="title">📈 K 线预测</span>
          <el-tag type="info" size="small">Kronos-small 模型</el-tag>
        </div>
      </template>

      <!-- 输入表单 -->
      <el-form :model="form" :rules="rules" ref="predictFormRef" :label-width="labelWidth" class="predict-form">
        <el-row :gutter="20" class="form-row">
          <el-col :xs="24" :sm="12" :md="8" :lg="6">
            <el-form-item label="股票代码" prop="stock_code">
              <el-input v-model="form.stock_code" placeholder="如：600519" clearable>
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
            </el-form-item>
          </el-col>
          <el-col :xs="12" :sm="12" :md="8" :lg="5">
            <el-form-item label="K 线周期" prop="period">
              <el-select v-model="form.period" style="width: 100%">
                <el-option label="日线" value="daily" />
                <el-option label="周线" value="weekly" />
                <el-option label="月线" value="monthly" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="12" :sm="12" :md="8" :lg="5">
            <el-form-item label="预测天数" prop="pred_len">
              <el-input-number v-model="form.pred_len" :min="1" :max="100" :step="1" style="width: 100%" controls-position="right" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="24" :md="24" :lg="8">
            <el-form-item>
              <el-button type="primary" @click="handlePredict" :loading="predicting" size="large" style="width: 100%">
                <el-icon><TrendCharts /></el-icon>
                {{ predicting ? '预测中...' : '开始预测' }}
              </el-button>
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 高级参数 -->
        <el-collapse v-model="activeCollapse" class="advanced-params">
          <el-collapse-item title="高级参数" name="advanced">
            <el-alert
              title="参数说明"
              type="info"
              :closable="false"
              show-icon
              class="param-tips"
            >
              <div class="tip-item">
                <strong>K 线周期：</strong>选择预测的 K 线时间周期。日线适合短线交易，周线适合中线趋势，月线适合长线投资。
              </div>
              <div class="tip-item">
                <strong>历史天数：</strong>用于预测的历史 K 线数据量。天数越多，模型学习的信息越充分，但计算时间也会增加。建议 365-730 天。
              </div>
              <div class="tip-item">
                <strong>采样温度：</strong>控制预测结果的随机性。值越小（如 0.5）预测越保守，趋势更平滑；值越大（如 1.5）预测越激进，波动更大。默认 1.0 为平衡值。
              </div>
              <div class="tip-item">
                <strong>Top P：</strong>核采样概率阈值。控制模型从哪些概率的选项中进行采样。值越小（如 0.7）预测越集中；值越大（如 1.0）预测越多样化。默认 0.9。
              </div>
            </el-alert>

            <el-row :gutter="20">
              <el-col :xs="24" :sm="12" :md="8">
                <el-form-item label="历史天数">
                  <el-input-number v-model="form.lookback_days" :min="30" :max="1000" :step="30" style="width: 100%" controls-position="right" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12" :md="8">
                <el-form-item label="采样温度">
                  <el-input-number v-model="form.temperature" :min="0.1" :max="2.0" :step="0.1" style="width: 100%" controls-position="right" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12" :md="8">
                <el-form-item label="Top P">
                  <el-input-number v-model="form.top_p" :min="0.1" :max="1.0" :step="0.1" style="width: 100%" controls-position="right" />
                </el-form-item>
              </el-col>
            </el-row>
          </el-collapse-item>
        </el-collapse>
      </el-form>

      <!-- 预测结果 -->
      <div v-if="predictionResult" class="prediction-result">
        <el-divider content-position="left">📊 预测结果</el-divider>

        <!-- 结果摘要 -->
        <div class="result-summary">
          <el-descriptions :column="4" border>
            <el-descriptions-item label="股票代码">
              <el-tag type="primary">{{ predictionResult.stock_code }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="预测时间">
              {{ formatDate(predictionResult.predict_time) }}
            </el-descriptions-item>
            <el-descriptions-item label="历史数据">
              {{ predictionResult.lookback }} 条
            </el-descriptions-item>
            <el-descriptions-item label="预测数据">
              <el-tag type="success">{{ predictionResult.pred_len }} 条</el-tag>
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <!-- 图表和表格左右布局 -->
        <div class="result-content">
          <!-- K 线图表 -->
          <div class="kline-chart" ref="chartRef"></div>

          <!-- 预测数据表格 -->
          <div class="prediction-table">
            <el-table :data="displayData" stripe style="width: 100%" max-height="500">
              <el-table-column prop="date" label="日期" width="120" />
              <el-table-column prop="open" label="开盘" width="80" />
              <el-table-column prop="high" label="最高" width="80" />
              <el-table-column prop="low" label="最低" width="80" />
              <el-table-column prop="close" label="收盘" width="80" />
              <el-table-column prop="volume" label="成交量" width="100" />
              <el-table-column label="类型" width="80">
                <template #default="scope">
                  <el-tag :type="scope.row.is_prediction ? 'success' : 'info'" size="small">
                    {{ scope.row.is_prediction ? '预测' : '历史' }}
                  </el-tag>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>
      </div>

      <!-- 空状态 -->
      <el-empty v-else-if="!predicting" description='输入股票代码，点击"开始预测"查看预测结果' :image-size="150" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8188'

const predictFormRef = ref(null)

// 响应式标签宽度
const labelWidth = computed(() => {
  const width = window.innerWidth
  if (width < 640) return 'auto' // xs
  if (width < 768) return '90px' // sm
  if (width < 992) return '100px' // md
  return '120px' // lg
})

// 表单数据
const form = reactive({
  stock_code: '',
  period: 'daily',
  pred_len: 30,
  lookback_days: 365,
  temperature: 1.0,
  top_p: 0.9
})

// 表单验证规则
const rules = {
  stock_code: [
    { required: true, message: '请输入股票代码', trigger: 'blur' },
    { pattern: /^\d{6}$/, message: '股票代码格式不正确（6 位数字）', trigger: 'blur' }
  ],
  pred_len: [
    { required: true, message: '请输入预测天数', trigger: 'blur' }
  ]
}

// 状态
const predicting = ref(false)
const predictionResult = ref(null)
const activeCollapse = ref('')
const chartRef = ref(null)

// 图表实例
let chartInstance = null

// 显示数据（历史 + 预测），按日期倒序
const displayData = computed(() => {
  if (!predictionResult.value) return []
  const allData = [
    ...predictionResult.value.historical_data,
    ...predictionResult.value.prediction_data
  ]
  // 按日期倒序排序
  return allData.sort((a, b) => new Date(b.date) - new Date(a.date))
})

/**
 * 执行预测
 */
const handlePredict = async () => {
  try {
    await predictFormRef.value.validate()
  } catch (error) {
    return
  }

  predicting.value = true
  predictionResult.value = null

  try {
    // 请求正序数据（最旧在前），表格自行倒序显示，图表直接使用
    const response = await axios.post(`${API_BASE}/api/predictor/predict`, {
      stock_code: form.stock_code,
      period: form.period,
      pred_len: form.pred_len,
      lookback_days: form.lookback_days,
      temperature: form.temperature,
      top_p: form.top_p,
      sort_order: 'asc'
    })

    predictionResult.value = response.data
    ElMessage.success('预测完成！')

    // 渲染图表
    await nextTick()
    renderChart()

  } catch (error) {
    console.error('预测失败:', error)
    ElMessage.error(error.response?.data?.detail || '预测失败，请稍后重试')
  } finally {
    predicting.value = false
  }
}

/**
 * 渲染 K 线图表
 */
const renderChart = () => {
  if (!chartRef.value) return

  // 初始化图表
  if (chartInstance) {
    chartInstance.dispose()
  }
  chartInstance = echarts.init(chartRef.value)

  // 后端已返回正序数据（最旧在前），直接使用
  const historicalData = predictionResult.value.historical_data.map(item => [
    item.open,
    item.close,
    item.low,
    item.high
  ])

  // 预测数据需要对齐到历史数据之后的位置
  const predictionDataAligned = []
  for (let i = 0; i < historicalData.length; i++) {
    predictionDataAligned.push([])
  }
  predictionResult.value.prediction_data.forEach(item => {
    predictionDataAligned.push([
      item.open,
      item.close,
      item.low,
      item.high
    ])
  })

  // 构建日期数组用于 x 轴
  const chartDates = [
    ...predictionResult.value.historical_data.map(item => item.date),
    ...predictionResult.value.prediction_data.map(item => item.date)
  ]

  // 打印调试信息
  console.log('历史数据:', historicalData)
  console.log('预测数据（对齐后）:', predictionDataAligned)
  console.log('日期数据:', displayData.value.map(item => item.date))
  
  // 打印数据范围
  if (historicalData.length > 0) {
    const allData = [...historicalData, ...predictionDataAligned.filter(d => d !== null)]
    const prices = allData.flat()
    console.log('价格范围:', {
      min: Math.min(...prices),
      max: Math.max(...prices),
      avg: prices.reduce((a, b) => a + b, 0) / prices.length
    })
  }

  // 分割线数据（历史数据的最后一天）
  const splitLineIndex = historicalData.length - 1

  // 配置项
  const option = {
    title: {
      text: `${predictionResult.value.stock_code} K 线预测`,
      left: 'center'
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      },
      formatter: function (params) {
        const date = params[0].axisValue
        let html = `<div style="font-weight: bold">${date}</div>`
        params.forEach(param => {
          const dataIndex = param.dataIndex
          // 根据系列名称判断是历史数据还是预测数据
          let value
          if (param.seriesName === '历史 K 线') {
            value = historicalData[dataIndex]
          } else if (param.seriesName === '预测 K 线') {
            value = predictionDataAligned[dataIndex]
          }
          
          if (value && Array.isArray(value) && value.length >= 4) {
            const open = value[0]
            const close = value[1]
            const low = value[2]
            const high = value[3]
            const color = close <= open ? '#ef232a' : '#14b14d'
            html += `<div style="color: ${color}">
              ${param.seriesName}: 开${open} 收${close} 低${low} 高${high}
            </div>`
          }
        })
        return html
      }
    },
    legend: {
      data: ['历史 K 线', '预测 K 线'],
      top: 30
    },
    grid: {
      left: '10%',
      right: '10%',
      bottom: '15%',
      top: '20%'
    },
    xAxis: {
      type: 'category',
      data: chartDates,
      axisLabel: {
        rotate: 45,
        interval: Math.max(0, Math.floor(displayData.value.length / 20) - 1)
      }
    },
    yAxis: {
      type: 'value',
      scale: true,  // 不强制从 0 开始
      axisLabel: {
        // 显示两位小数
        formatter: '{value}'
      },
      splitLine: {
        show: true,
        lineStyle: {
          type: 'dashed'
        }
      },
      // 设置最小/最大值函数，确保图表不会压扁
      min: (value) => {
        return value.min > 0 ? value.min * 0.98 : value.min * 1.02
      },
      max: (value) => {
        return value.max > 0 ? value.max * 1.02 : value.max * 0.98
      }
    },
    dataZoom: [
      {
        type: 'inside',
        start: Math.max(0, 100 - (historicalData.length + predictionResult.value.prediction_data.length) / 2),
        end: 100
      },
      {
        show: true,
        type: 'slider',
        top: '90%',
        start: Math.max(0, 100 - (historicalData.length + predictionResult.value.prediction_data.length) / 2),
        end: 100
      }
    ],
    series: [
      {
        name: '历史 K 线',
        type: 'candlestick',
        data: historicalData,
        itemStyle: {
          color: '#ef232a',
          color0: '#14b14d',
          borderColor: '#ef232a',
          borderColor0: '#14b14d'
        }
      },
      {
        name: '预测 K 线',
        type: 'candlestick',
        data: predictionDataAligned,
        itemStyle: {
          color: '#91cc75',
          color0: '#5470c6',
          borderColor: '#91cc75',
          borderColor0: '#5470c6'
        },
        markLine: {
          silent: true,
          symbol: 'none',
          label: {
            formatter: '预测起点',
            position: 'start'
          },
          data: [
            {
              xAxis: splitLineIndex,
              lineStyle: {
                color: '#fac858',
                width: 2,
                type: 'dashed'
              }
            }
          ]
        }
      }
    ]
  }

  chartInstance.setOption(option)

  // 响应式调整
  const resizeObserver = new ResizeObserver(() => {
    chartInstance && chartInstance.resize()
  })
  resizeObserver.observe(chartRef.value)
  
  // 保存 observer 引用以便清理
  chartRef.value._resizeObserver = resizeObserver
}

/**
 * 格式化日期
 */
const formatDate = (dateStr) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 生命周期
onMounted(() => {
  // 可以在这里加载支持的模型列表
})

// 清理
import { onUnmounted } from 'vue'
onUnmounted(() => {
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (chartRef.value && chartRef.value._resizeObserver) {
    chartRef.value._resizeObserver.disconnect()
    chartRef.value._resizeObserver = null
  }
})
</script>

<style scoped>
.stock-analysis-container {
  padding: 20px;
  max-width: 1600px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  
  .title {
    font-size: 18px;
    font-weight: bold;
  }
}

.predict-form {
  margin-bottom: 20px;
}

.form-row {
  margin-bottom: 10px;
}

/* 响应式调整 */
@media (max-width: 768px) {
  .stock-analysis-container {
    padding: 10px;
  }
  
  .card-header {
    flex-direction: column;
    gap: 10px;
  }
  
  .card-header .title {
    font-size: 16px;
  }
  
  .predict-form :deep(.el-form-item__label) {
    font-size: 13px;
  }
}

@media (max-width: 640px) {
  .predict-form :deep(.el-form-item) {
    margin-bottom: 18px;
  }
  
  .predict-form :deep(.el-form-item__label) {
    line-height: 32px;
  }
}

.advanced-params {
  margin-top: 10px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  
  :deep(.el-collapse-item__header) {
    padding-left: 20px;
    font-size: 14px;
  }
  
  :deep(.el-collapse-item__content) {
    padding: 15px 20px;
    background: #f5f7fa;
  }
  
  .param-tips {
    margin-bottom: 15px;
    
    .tip-item {
      margin: 8px 0;
      line-height: 1.6;
      font-size: 13px;
      color: #606266;
      
      strong {
        color: #303133;
      }
    }
  }
}

.prediction-result {
  margin-top: 30px;
  
  .result-summary {
    margin-bottom: 20px;
  }
  
  .result-content {
    display: flex;
    gap: 20px;
    
    .kline-chart {
      flex: 1;
      min-width: 0;
      height: 500px;
      border: 1px solid #e4e7ed;
      border-radius: 4px;
      padding: 20px;
    }
    
    .prediction-table {
      flex: 0 0 450px;
      min-width: 0;
    }
  }
  
  @media (max-width: 1200px) {
    .result-content {
      flex-direction: column;
      
      .kline-chart {
        width: 100%;
        height: 400px;
      }
      
      .prediction-table {
        flex: 1;
        width: 100%;
      }
    }
  }
  
  .prediction-table {
    margin-top: 20px;
  }
}

/* 结果摘要响应式 */
@media (max-width: 992px) {
  .prediction-result :deep(.el-descriptions) {
    grid-template-columns: repeat(2, 1fr) !important;
  }
}

@media (max-width: 640px) {
  .prediction-result :deep(.el-descriptions) {
    grid-template-columns: 1fr !important;
  }
  
  .prediction-result .kline-chart {
    height: 400px;
    padding: 10px;
  }
}
</style>
