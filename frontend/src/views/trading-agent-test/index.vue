<template>
  <div class="trading-agent-test">
    <el-card class="box-card">
      <template #header>
        <div class="card-header">
          <span>🤖 Trading Agent 测试平台</span>
          <el-tag type="success" v-if="agentStatus.connected">已连接</el-tag>
          <el-tag type="danger" v-else>未连接</el-tag>
        </div>
      </template>

      <!-- 配置区域 -->
      <el-form :model="config" label-width="120px" size="default">
        <el-divider content-position="left">📋 基本配置</el-divider>
        
        <el-form-item label="股票代码">
          <el-input v-model="config.stockCode" placeholder="例如：600519" style="width: 200px;">
            <template #prepend>
              <el-select v-model="config.market" style="width: 80px;">
                <el-option label="沪市" value="SH" />
                <el-option label="深市" value="SZ" />
              </el-select>
            </template>
          </el-input>
        </el-form-item>

        <el-form-item label="操作类型">
          <el-radio-group v-model="config.action">
            <el-radio-button label="ANALYZE">分析</el-radio-button>
            <el-radio-button label="BUY">买入</el-radio-button>
            <el-radio-button label="SELL">卖出</el-radio-button>
            <el-radio-button label="HOLD">持仓</el-radio-button>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="启用风控">
          <el-switch v-model="config.enableRiskControl" />
        </el-form-item>

        <el-form-item label="最大迭代次数">
          <el-input-number v-model="config.maxIterations" :min="1" :max="50" />
        </el-form-item>

        <el-divider content-position="left">💰 持仓信息（用于风控）</el-divider>

        <el-form-item label="当前仓位比例">
          <el-slider v-model="position.position_ratio" :min="0" :max="100" show-input />
        </el-form-item>

        <el-form-item label="可用现金">
          <el-input-number v-model="position.cash_available" :min="0" :step="10000" />
        </el-form-item>

        <el-form-item label="总资产">
          <el-input-number v-model="position.total_assets" :min="0" :step="10000" />
        </el-form-item>

        <el-form-item label="盈亏比例">
          <el-slider v-model="position.profit_loss" :min="-100" :max="100" :step="1" show-input />
        </el-form-item>

        <el-form-item label="今日交易次数">
          <el-input-number v-model="position.today_trades" :min="0" :max="10" />
        </el-form-item>

        <el-divider content-position="left" />

        <el-form-item>
          <el-button type="primary" @click="startTest" :loading="isRunning" :disabled="!agentStatus.connected">
            {{ isRunning ? '运行中...' : '开始测试' }}
          </el-button>
          <el-button @click="stopTest" :disabled="!isRunning">停止</el-button>
          <el-button @click="clearLogs">清空日志</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 实时日志区域 -->
    <el-card class="log-card" style="margin-top: 20px;">
      <template #header>
        <div class="card-header">
          <span>📊 实时日志</span>
          <el-button size="small" @click="scrollToBottom">滚动到底部</el-button>
        </div>
      </template>

      <div class="log-container" ref="logContainer">
        <div v-for="(log, index) in logs" :key="index" :class="['log-item', `log-${log.type}`]">
          <span class="log-time">{{ log.time }}</span>
          <el-tag :type="getLogTagType(log.type)" size="small" class="log-tag">
            {{ log.type }}
          </el-tag>
          <span class="log-message">{{ log.message }}</span>
        </div>
        <div v-if="logs.length === 0" class="no-logs">暂无日志</div>
      </div>
    </el-card>

    <!-- 结果展示区域 -->
    <el-card class="result-card" style="margin-top: 20px;" v-if="testResult">
      <template #header>
        <span>📈 测试结果</span>
      </template>

      <el-descriptions :column="2" border>
        <el-descriptions-item label="执行状态">
          <el-tag :type="testResult.success ? 'success' : 'danger'">
            {{ testResult.success ? '成功' : '失败' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="迭代次数">
          {{ testResult.iterations || 0 }}
        </el-descriptions-item>
        <el-descriptions-item label="工具调用次数">
          {{ testResult.tool_calls || 0 }}
        </el-descriptions-item>
        <el-descriptions-item label="耗时">
          {{ testResult.duration || 0 }}ms
        </el-descriptions-item>
      </el-descriptions>

      <el-alert
        :title="testResult.success ? '测试成功' : '测试失败'"
        :type="testResult.success ? 'success' : 'error'"
        :closable="false"
        style="margin-top: 15px;"
      >
        <div class="result-content">{{ testResult.content }}</div>
      </el-alert>

      <!-- 风控结果 -->
      <el-alert
        v-if="testResult.validation_result"
        title="风控校验结果"
        :type="testResult.validation_result.passed ? 'success' : 'warning'"
        :closable="false"
        style="margin-top: 15px;"
      >
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="是否通过">
            {{ testResult.validation_result.passed ? '是' : '否' }}
          </el-descriptions-item>
          <el-descriptions-item label="止损检查" v-if="testResult.validation_result.stop_loss_check !== undefined">
            {{ testResult.validation_result.stop_loss_check ? '通过' : '未通过' }}
          </el-descriptions-item>
          <el-descriptions-item label="仓位检查" v-if="testResult.validation_result.position_check !== undefined">
            {{ testResult.validation_result.position_check ? '通过' : '未通过' }}
          </el-descriptions-item>
          <el-descriptions-item label="现金检查" v-if="testResult.validation_result.cash_check !== undefined">
            {{ testResult.validation_result.cash_check ? '通过' : '未通过' }}
          </el-descriptions-item>
          <el-descriptions-item label="频率检查" v-if="testResult.validation_result.frequency_check !== undefined">
            {{ testResult.validation_result.frequency_check ? '通过' : '未通过' }}
          </el-descriptions-item>
          <el-descriptions-item label="拒绝原因" v-if="testResult.validation_result.reject_reason">
            {{ testResult.validation_result.reject_reason }}
          </el-descriptions-item>
          <el-descriptions-item label="强制操作" v-if="testResult.validation_result.forced_action">
            {{ testResult.validation_result.forced_action }}
          </el-descriptions-item>
        </el-descriptions>
      </el-alert>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'

// Agent 状态
const agentStatus = reactive({
  connected: false
})

// 配置
const config = reactive({
  stockCode: '600519',
  market: 'SH',
  action: 'ANALYZE',
  enableRiskControl: true,
  maxIterations: 20
})

// 持仓信息
const position = reactive({
  position_ratio: 20,
  cash_available: 200000,
  total_assets: 500000,
  profit_loss: 5,
  today_trades: 0
})

// 运行状态
const isRunning = ref(false)
const logs = ref([])
const testResult = ref(null)
const logContainer = ref(null)

// 格式化时间
function formatTime(date) {
  return date.toLocaleTimeString('zh-CN', { hour12: false }) + '.' + date.getMilliseconds().toString().padStart(3, '0')
}

// 添加日志
function addLog(type, message) {
  logs.value.push({
    time: formatTime(new Date()),
    type,
    message
  })
  scrollToBottom()
}

// 获取日志标签类型
function getLogTagType(type) {
  const typeMap = {
    'start': 'success',
    'thinking': 'warning',
    'tool_call': 'info',
    'risk_check': 'warning',
    'end': 'success',
    'error': 'danger'
  }
  return typeMap[type] || 'info'
}

// 滚动到底部
function scrollToBottom() {
  nextTick(() => {
    if (logContainer.value) {
      logContainer.value.scrollTop = logContainer.value.scrollHeight
    }
  })
}

// 清空日志
function clearLogs() {
  logs.value = []
  testResult.value = null
}

// 开始测试
async function startTest() {
  if (isRunning.value) return

  console.log('开始测试...')
  isRunning.value = true
  testResult.value = null
  addLog('start', `开始测试 - ${config.stockCode} - ${config.action}`)

  try {
    // 构建请求数据
    const requestData = {
      symbol: `${config.stockCode}.${config.market}`,
      action: config.action === 'ANALYZE' ? null : config.action,
      enable_risk_control: config.enableRiskControl,
      max_iterations: config.maxIterations,
      current_position: {
        position_ratio: position.position_ratio / 100,
        cash_available: position.cash_available,
        total_assets: position.total_assets,
        profit_loss: position.profit_loss / 100,
      },
      today_trades: position.today_trades
    }

    console.log('发送请求:', requestData)
    addLog('info', `发送测试请求到 /api/trading-agent/test`)

    // 使用项目的 request 工具发送请求
    const data = await request({
      url: '/trading-agent/test',
      method: 'post',
      data: requestData
    })
    
    console.log('收到响应:', data)
    
    // 处理结果
    testResult.value = {
      success: data.success,
      content: data.content,
      iterations: data.iterations,
      tool_calls: data.tool_calls,
      duration: data.duration,
      validation_result: data.validation_result
    }

    addLog('end', `测试完成 - ${data.success ? '成功' : '失败'}`)
    
    if (data.success) {
      ElMessage.success('测试成功')
    } else {
      ElMessage.error(data.content || '测试失败')
    }

  } catch (error) {
    console.error('测试失败:', error)
    addLog('error', `测试失败：${error.message}`)
    ElMessage.error(`测试失败：${error.message}`)
    testResult.value = {
      success: false,
      content: error.message
    }
  } finally {
    isRunning.value = false
  }
}

// 停止测试
function stopTest() {
  isRunning.value = false
  addLog('info', '测试已停止')
  ElMessage.info('测试已停止')
}

// 检查 Agent 连接状态
async function checkAgentStatus() {
  try {
    const response = await fetch('/api/trading-agent/status')
    const data = await response.json()
    agentStatus.connected = data.connected
  } catch (error) {
    agentStatus.connected = false
  }
}

// 生命周期
onMounted(() => {
  checkAgentStatus()
  // 每 5 秒检查一次状态
  const interval = setInterval(checkAgentStatus, 5000)
  onUnmounted(() => clearInterval(interval))
})
</script>

<style scoped>
.trading-agent-test {
  padding: 20px;
  max-width: 1200px;
  margin: 0 auto;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
}

.log-card {
  height: 400px;
}

.log-container {
  height: 320px;
  overflow-y: auto;
  background-color: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
  font-family: 'Courier New', monospace;
  font-size: 13px;
}

.log-item {
  display: flex;
  align-items: center;
  padding: 5px 0;
  border-bottom: 1px solid #eee;
}

.log-time {
  color: #909399;
  margin-right: 10px;
  min-width: 100px;
}

.log-tag {
  margin-right: 10px;
  min-width: 80px;
}

.log-message {
  flex: 1;
  color: #303133;
}

.log-start .log-message {
  color: #67c23a;
}

.log-thinking .log-message {
  color: #e6a23c;
}

.log-tool_call .log-message {
  color: #409eff;
}

.log-risk_check .log-message {
  color: #e6a23c;
}

.log-end .log-message {
  color: #67c23a;
}

.log-error .log-message {
  color: #f56c6c;
}

.no-logs {
  text-align: center;
  color: #909399;
  padding: 20px;
}

.result-content {
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
