<template>
  <div class="trading-page">

    <!-- Top bar: service control -->
    <div class="top-bar">
      <div class="top-bar-left">
        <span class="top-title">交易服务</span>
        <el-tag :type="statusTag" size="small" style="margin-left:8px">{{ statusLabel }}</el-tag>
      </div>
      <div class="top-bar-center">
        <el-button type="success" size="default" :disabled="serviceRunning" @click="startTrading" style="width:120px">
          启动
        </el-button>
        <el-button type="danger" size="default" :disabled="!serviceRunning" @click="stopTrading" style="width:120px">
          停止
        </el-button>
      </div>
      <div class="top-bar-right">
        <el-button size="small" @click="clearData('logs')">清除日志</el-button>
        <el-button size="small" type="warning" plain @click="clearData('decisions')">清除决策</el-button>
        <el-button size="small" type="danger" plain @click="clearData('all')">清除全部</el-button>
      </div>
    </div>

    <!-- Main content -->
    <div class="main-content">

    <!-- Left: Device + Video -->
    <div class="panel panel-device">
      <div class="panel-header">
        <span class="panel-title">设备</span>
        <el-button size="small" :loading="loadingDevices" @click="refreshDevices">刷新</el-button>
      </div>

      <!-- Device list -->
      <div class="device-list">
        <div
          v-for="d in devices"
          :key="d.serial"
          :class="['device-item', { selected: selectedSerial === d.serial }]"
          @click="selectedSerial = d.serial"
        >
          <el-icon><Monitor /></el-icon>
          <span class="device-serial">{{ d.serial }}</span>
          <el-tag size="small" type="info" style="margin-left:auto">{{ d.state }}</el-tag>
        </div>
        <div v-if="!loadingDevices && devices.length === 0" class="hint-text">未检测到 ADB 设备</div>
      </div>

      <!-- Connect / disconnect bar -->
      <div class="device-actions">
        <template v-if="!deviceConnected">
          <el-button type="primary" size="small" :disabled="!selectedSerial" :loading="connecting" @click="connectDevice" style="width:100%">
            连接设备
          </el-button>
        </template>
        <template v-else>
          <div style="display:flex;align-items:center;gap:8px;width:100%">
            <el-tag type="success" size="small" class="serial-tag">{{ connectedSerial }}</el-tag>
            <el-button size="small" type="danger" plain @click="disconnectDevice" style="margin-left:auto">断开</el-button>
          </div>
        </template>
      </div>

      <!-- Video -->
      <div class="video-wrap">
        <canvas ref="videoCanvas" class="video-canvas" :class="{ visible: videoReady }" />
        <div v-if="!videoReady" class="video-overlay">
          <template v-if="videoActive">
            <el-icon :size="32" color="#409eff" class="spin"><Loading /></el-icon>
            <span>等待视频流...</span>
          </template>
          <template v-else>
            <el-icon :size="32" color="#c0c4cc"><VideoPlay /></el-icon>
            <span>连接设备后可查看屏幕</span>
          </template>
        </div>
        <div v-if="!webCodecsSupported" class="no-webcodecs">
          浏览器不支持 WebCodecs（需 Chrome 94+）
        </div>
      </div>
    </div>

    <!-- Middle: Logs -->
    <div class="panel panel-logs">
      <div class="panel-header">
        <span class="panel-title">运行日志</span>
        <div style="display:flex;align-items:center;gap:8px">
          <el-switch v-model="autoScroll" size="small" active-text="自动滚动" />
          <el-button size="small" @click="scrollToBottom">底部</el-button>
        </div>
      </div>

      <!-- Filter tabs -->
      <div class="filter-bar">
        <span
          v-for="f in logFilters"
          :key="f.key"
          :class="['filter-chip', `chip-${f.key}`, { active: activeFilters.has(f.key) }]"
          @click="toggleFilter(f.key)"
        >{{ f.label }}</span>
      </div>

      <!-- Log entries -->
      <div class="log-body" ref="logBody">
        <div
          v-for="(log, idx) in filteredLogs"
          :key="idx"
          :class="['log-row', `row-${log.type}`]"
        >
          <span class="log-time">{{ fmtTime(log.time) }}</span>
          <span :class="['log-type', `type-${log.type}`]">{{ log.type }}</span>
          <span
            v-if="log.type === 'thinking'"
            class="log-msg thinking-msg"
            :class="{ collapsed: collapsed.has(idx) }"
            @click="toggleCollapse(idx)"
          >{{ log.message }}</span>
          <span v-else class="log-msg">{{ log.message }}</span>
        </div>
        <div v-if="filteredLogs.length === 0" class="log-empty">暂无日志</div>
      </div>
    </div>

    <!-- Right: Wakeup tasks -->
    <div class="panel panel-ctrl">
      <div class="panel-header">
        <span class="panel-title">唤醒任务</span>
        <el-tag type="info" size="small">{{ wakeupTasks.length }}</el-tag>
      </div>
      <div class="ctrl-body">
        <div class="wakeup-list">
          <div v-for="t in wakeupTasks" :key="t.task_id" class="wakeup-row">
            <span class="wakeup-symbol">{{ t.symbol }}</span>
            <span class="wakeup-time">{{ fmtWakeup(t.scheduled_time) }}</span>
            <el-tag size="small" :type="t.status === 'running' ? 'warning' : 'info'">{{ t.status }}</el-tag>
          </div>
          <div v-if="wakeupTasks.length === 0" class="hint-text">无待执行唤醒任务</div>
        </div>
      </div>
    </div>

    </div><!-- end main-content -->
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Monitor, VideoPlay, Loading } from '@element-plus/icons-vue'
import request from '@/utils/request'

// ---- WebSocket URL ----
function wsUrl(path) {
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${location.host}${path}`
}

// ---- Device ----
const devices = ref([])
const selectedSerial = ref(null)
const deviceConnected = ref(false)
const connectedSerial = ref(null)
const connecting = ref(false)
const loadingDevices = ref(false)

async function refreshDevices() {
  loadingDevices.value = true
  try {
    const res = await request({ url: '/trading/devices', method: 'get' })
    devices.value = res.devices || []
  } catch { devices.value = [] }
  finally { loadingDevices.value = false }
}

async function connectDevice() {
  if (!selectedSerial.value) return
  connecting.value = true
  try {
    const res = await request({ url: '/trading/device/connect', method: 'post', data: { serial: selectedSerial.value } })
    if (res.success) {
      deviceConnected.value = true
      connectedSerial.value = selectedSerial.value
      ElMessage.success('设备已连接')
      startVideo()
    } else {
      ElMessage.error(res.error || '连接失败')
    }
  } catch (e) { ElMessage.error(e.message || '连接失败') }
  finally { connecting.value = false }
}

async function disconnectDevice() {
  stopVideo()
  await request({ url: '/trading/device/disconnect', method: 'post' }).catch(() => {})
  deviceConnected.value = false
  connectedSerial.value = null
}

// ---- Video (WebCodecs) ----
const videoCanvas = ref(null)
const videoActive = ref(false)
const videoReady = ref(false)
const webCodecsSupported = ref(typeof VideoDecoder !== 'undefined')
let videoWs = null
let decoder = null
let ctx2d = null
let _configured = false
let _videoWidth = 720
let _videoHeight = 1280
let _spsNal = null   // raw SPS bytes (no start code)
let _ppsNal = null   // raw PPS bytes (no start code)
let _frameTs = 0     // monotonic timestamp counter (microseconds)

function startVideo() {
  if (!webCodecsSupported.value) { ElMessage.warning('需要 Chrome 94+'); return }
  _configured = false
  _videoWidth = 720
  _videoHeight = 1280
  _spsNal = null
  _ppsNal = null
  _frameTs = 0
  decoder = new VideoDecoder({
    output(frame) {
      const c = videoCanvas.value
      if (!c) { frame.close(); return }
      if (c.width !== frame.displayWidth || c.height !== frame.displayHeight) {
        c.width = frame.displayWidth
        c.height = frame.displayHeight
      }
      if (!ctx2d) ctx2d = c.getContext('2d')
      ctx2d.drawImage(frame, 0, 0)
      frame.close()
      videoReady.value = true
    },
    error(e) { console.warn('VideoDecoder error:', e); _configured = false },
  })
  videoWs = new WebSocket(wsUrl('/api/trading/video'))
  videoWs.binaryType = 'arraybuffer'
  videoWs.onmessage = ev => {
    if (typeof ev.data === 'string') {
      try {
        const msg = JSON.parse(ev.data)
        if (msg.type === 'meta') {
          if (msg.width) _videoWidth = msg.width
          if (msg.height) _videoHeight = msg.height
        }
      } catch {}
      return
    }
    feedFrame(new Uint8Array(ev.data))
  }
  videoWs.onclose = () => { videoActive.value = false; videoReady.value = false }
  videoWs.onerror = () => ElMessage.error('视频连接失败')
  videoActive.value = true
}

function stopVideo() {
  videoWs?.close(); videoWs = null
  try { decoder?.close() } catch {}; decoder = null
  if (ctx2d && videoCanvas.value) ctx2d.clearRect(0, 0, videoCanvas.value.width, videoCanvas.value.height)
  videoActive.value = false
  videoReady.value = false
  ctx2d = null
  _configured = false
  _spsNal = null
  _ppsNal = null
}

// Split Annex-B stream into raw NAL units (no start codes)
function parseNalUnits(data) {
  const nals = []
  let start = -1
  for (let i = 0; i + 2 < data.length; i++) {
    if (data[i] === 0 && data[i+1] === 0 && data[i+2] === 1) {
      if (start >= 0) {
        let end = i
        while (end > start && data[end - 1] === 0) end--
        if (end > start) nals.push(data.subarray(start, end))
      }
      start = i + 3
      i += 2
    }
  }
  if (start >= 0 && start < data.length) nals.push(data.subarray(start))
  return nals
}

// Build AVC configuration record (avcC) for WebCodecs description field
function buildAvcDescription(sps, pps) {
  const buf = new Uint8Array(11 + sps.length + pps.length)
  let i = 0
  buf[i++] = 1          // configurationVersion
  buf[i++] = sps[1]     // AVCProfileIndication
  buf[i++] = sps[2]     // profile_compatibility
  buf[i++] = sps[3]     // AVCLevelIndication
  buf[i++] = 0xFF       // lengthSizeMinusOne = 3 → 4-byte NAL length prefix
  buf[i++] = 0xE1       // numSPS = 1
  buf[i++] = (sps.length >> 8) & 0xFF
  buf[i++] = sps.length & 0xFF
  buf.set(sps, i); i += sps.length
  buf[i++] = 0x01       // numPPS = 1
  buf[i++] = (pps.length >> 8) & 0xFF
  buf[i++] = pps.length & 0xFF
  buf.set(pps, i)
  return buf
}

// Convert array of raw NAL units to AVCC format (4-byte length prefix per NAL)
function nalToAvcc(nals) {
  const total = nals.reduce((s, n) => s + 4 + n.length, 0)
  const out = new Uint8Array(total)
  const dv = new DataView(out.buffer)
  let off = 0
  for (const nal of nals) {
    dv.setUint32(off, nal.length, false)
    out.set(nal, off + 4)
    off += 4 + nal.length
  }
  return out
}

function feedFrame(data) {
  if (!decoder || decoder.state === 'closed') return

  const nals = parseNalUnits(data)
  if (nals.length === 0) return

  let gotSPS = false, gotPPS = false
  const frameNals = []
  let isKey = false

  for (const nal of nals) {
    if (nal.length === 0) continue
    const type = nal[0] & 0x1f
    if (type === 7) { _spsNal = nal.slice(); gotSPS = true }
    else if (type === 8) { _ppsNal = nal.slice(); gotPPS = true }
    else if (type === 5) { isKey = true; frameNals.push(nal) }
    else if (type >= 1 && type <= 4) { frameNals.push(nal) }  // non-IDR slice
    // skip SEI (type 6) and other metadata NALs
  }

  // (Re)configure decoder when we have fresh SPS+PPS
  if ((gotSPS || gotPPS) && _spsNal && _ppsNal) {
    const description = buildAvcDescription(_spsNal, _ppsNal)
    const codec = `avc1.${_spsNal[1].toString(16).padStart(2,'0')}${_spsNal[2].toString(16).padStart(2,'0')}${_spsNal[3].toString(16).padStart(2,'0')}`
    const codedWidth = Math.ceil(_videoWidth / 16) * 16
    const codedHeight = Math.ceil(_videoHeight / 16) * 16
    try {
      if (_configured) decoder.flush().catch(() => {})
      decoder.configure({ codec, codedWidth, codedHeight, description, optimizeForLatency: true })
      _configured = true
      console.log(`[video] configured: ${codec} ${codedWidth}x${codedHeight}`)
    } catch(e) {
      console.error('[video] configure failed:', e)
      return
    }
  }

  if (frameNals.length === 0 || !_configured) return

  const avcc = nalToAvcc(frameNals)
  try {
    decoder.decode(new EncodedVideoChunk({ type: isKey ? 'key' : 'delta', timestamp: _frameTs, data: avcc }))
    _frameTs += 33333
  } catch(e) {
    console.warn('[video] decode error:', e)
    _configured = false
  }
}

watch(deviceConnected, v => {
  if (v) {
    if (!videoActive.value) startVideo()
  } else {
    _configured = false
  }
})

// ---- Logs ----
const logs = ref([])
const logBody = ref(null)
const autoScroll = ref(true)
const collapsed = reactive(new Set())
const logFilters = [
  { key: 'all', label: '全部' },
  { key: 'thinking', label: '思考' },
  { key: 'tool', label: '工具' },
  { key: 'decision', label: '决策' },
  { key: 'risk', label: '风控' },
  { key: 'system', label: '系统' },
  { key: 'error', label: '错误' },
]
const activeFilters = reactive(new Set(['all']))

const filteredLogs = computed(() =>
  activeFilters.has('all') ? logs.value : logs.value.filter(l => activeFilters.has(l.type))
)

function toggleFilter(key) {
  if (key === 'all') { activeFilters.clear(); activeFilters.add('all'); return }
  activeFilters.delete('all')
  activeFilters.has(key) ? activeFilters.delete(key) : activeFilters.add(key)
  if (activeFilters.size === 0) activeFilters.add('all')
}

function toggleCollapse(idx) {
  collapsed.has(idx) ? collapsed.delete(idx) : collapsed.add(idx)
}

function scrollToBottom() {
  nextTick(() => { if (logBody.value) logBody.value.scrollTop = logBody.value.scrollHeight })
}

let logWs = null

function startLogStream() {
  logWs?.close()
  logWs = new WebSocket(wsUrl('/api/trading/logs/stream'))
  logWs.onmessage = ev => {
    try {
      const log = JSON.parse(ev.data)
      logs.value.push(log)
      if (logs.value.length > 500) logs.value.splice(0, logs.value.length - 500)
      if (autoScroll.value) scrollToBottom()
    } catch {}
  }
}

function fmtTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleTimeString('zh-CN', { hour12: false }) + '.' + String(d.getMilliseconds()).padStart(3,'0')
}

// ---- Service ----
const serviceRunning = ref(false)
const serviceStatus = ref('idle')
const wakeupTasks = ref([])
let statusTimer = null

const statusLabel = computed(() => ({ idle:'空闲', running:'运行中', completed:'已完成', error:'异常' }[serviceStatus.value] || serviceStatus.value))
const statusTag = computed(() => ({ idle:'info', running:'success', completed:'', error:'danger' }[serviceStatus.value] || 'info'))

async function fetchStatus() {
  try {
    const res = await request({ url: '/trading/status', method: 'get' })
    const d = res.data || {}
    serviceRunning.value = !!d.service_running
    serviceStatus.value = d.service_status || 'idle'
    wakeupTasks.value = d.wakeup_tasks || []
    if (d.device_connected && !deviceConnected.value) {
      deviceConnected.value = true
      connectedSerial.value = d.device_serial || null
    }
  } catch {}
}

async function startTrading() {
  try {
    const res = await request({ url: '/trading/start', method: 'post', data: {} })
    if (res.success) { serviceRunning.value = true; serviceStatus.value = 'running'; ElMessage.success('已启动') }
    else ElMessage.error(res.error || '启动失败')
  } catch (e) { ElMessage.error(e.message || '启动失败') }
}

async function stopTrading() {
  await request({ url: '/trading/stop', method: 'post' }).catch(() => {})
  serviceRunning.value = false; serviceStatus.value = 'idle'
  ElMessage.info('已停止')
}

async function clearData(scope) {
  const labels = { logs:'日志', decisions:'决策记录', all:'全部数据' }
  try { await ElMessageBox.confirm(`确认清除${labels[scope]}？`, '提示', { type: 'warning' }) } catch { return }
  await request({ url: `/trading/history?scope=${scope}`, method: 'delete' }).catch(() => {})
  if (scope !== 'decisions') logs.value = []
  ElMessage.success('已清除')
}

function fmtWakeup(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${(d.getMonth()+1).toString().padStart(2,'0')}-${d.getDate().toString().padStart(2,'0')} ` +
    d.toLocaleTimeString('zh-CN', { hour12:false, hour:'2-digit', minute:'2-digit' })
}

// ---- Lifecycle ----
onMounted(async () => {
  await Promise.all([refreshDevices(), fetchStatus()])
  try {
    const res = await request({ url: '/trading/logs', method: 'get' })
    logs.value = res.logs || []
  } catch {}
  startLogStream()
  statusTimer = setInterval(fetchStatus, 5000)
})

onUnmounted(() => {
  clearInterval(statusTimer)
  logWs?.close(); logWs = null
  stopVideo()
})
</script>

<style scoped>
.trading-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 52px);
  overflow: hidden;
  font-size: 13px;
}

/* ---- Top bar ---- */
.top-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 10px 16px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
}
.top-bar-left  { display: flex; align-items: center; min-width: 120px; }
.top-bar-center { display: flex; gap: 8px; flex: 1; justify-content: center; }
.top-bar-right { display: flex; gap: 6px; }
.top-title { font-size: 14px; font-weight: 600; color: #303133; }

/* ---- Main content row ---- */
.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
}

/* ---- Panel base ---- */
.panel { display: flex; flex-direction: column; overflow: hidden; }

.panel-device { width: 300px; min-width: 240px; border-right: 1px solid #e4e7ed; background: #fff; }
.panel-logs   { flex: 1; border-right: 1px solid #e4e7ed; background: #fff; }
.panel-ctrl   { width: 220px; min-width: 180px; background: #fff; }

.panel-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 8px 12px;
  border-bottom: 1px solid #e4e7ed;
  background: #fafafa;
  flex-shrink: 0;
}
.panel-title { font-size: 13px; font-weight: 600; color: #303133; }

/* ---- Device panel ---- */
.device-list {
  flex-shrink: 0;
  max-height: 120px;
  overflow-y: auto;
  border-bottom: 1px solid #f0f2f5;
}
.device-item {
  display: flex; align-items: center; gap: 8px;
  padding: 7px 12px; cursor: pointer; transition: background .12s;
}
.device-item:hover  { background: #f5f7fa; }
.device-item.selected { background: #ecf5ff; }
.device-serial { font-family: monospace; font-size: 12px; color: #303133; flex: 1; }

.device-actions {
  padding: 8px 12px;
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
}
.serial-tag { font-family: monospace; font-size: 11px; max-width: 130px; overflow: hidden; text-overflow: ellipsis; }

/* ---- Video ---- */
.video-wrap {
  flex: 1;
  position: relative;
  background: #111;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  min-height: 0;
}
.video-canvas {
  max-width: 100%; max-height: 100%;
  object-fit: contain;
  display: none;
}
.video-canvas.visible { display: block; }

.video-overlay {
  display: flex; flex-direction: column; align-items: center; gap: 10px;
  color: #888; font-size: 12px;
}
@keyframes spin { to { transform: rotate(360deg); } }
.spin { animation: spin 1s linear infinite; }

.no-webcodecs {
  position: absolute; bottom: 6px; left: 0; right: 0;
  text-align: center; font-size: 11px; color: #e6a23c;
  background: rgba(0,0,0,.5); padding: 3px;
}

/* ---- Logs panel ---- */
.filter-bar {
  display: flex; flex-wrap: wrap; gap: 4px;
  padding: 7px 10px;
  border-bottom: 1px solid #e4e7ed;
  background: #fafafa;
  flex-shrink: 0;
}
.filter-chip {
  padding: 2px 10px; border-radius: 12px; cursor: pointer;
  font-size: 11px; border: 1px solid #dcdfe6; color: #909399;
  background: #fff;
  transition: all .15s; user-select: none;
}
.filter-chip.active            { background: #f0f2f5; color: #303133; border-color: #c0c4cc; }
.filter-chip.chip-thinking.active { color: #b85c00; border-color: #e6a23c; background: #fdf6ec; }
.filter-chip.chip-tool.active     { color: #1a5fa8; border-color: #409eff; background: #ecf5ff; }
.filter-chip.chip-decision.active { color: #1a7a4e; border-color: #67c23a; background: #f0f9eb; }
.filter-chip.chip-risk.active     { color: #8a6f00; border-color: #e6a23c; background: #fdf6ec; }
.filter-chip.chip-error.active    { color: #c0392b; border-color: #f56c6c; background: #fef0f0; }
.filter-chip.chip-system.active   { color: #4a6741; border-color: #909399; background: #f4f4f5; }

.log-body {
  flex: 1; overflow-y: auto;
  padding: 2px 0;
  background: #f8f9fb;
  font-family: 'SF Mono', 'Fira Code', monospace;
  font-size: 12px;
}

.log-row {
  display: flex; align-items: baseline; gap: 6px;
  padding: 3px 10px;
  border-bottom: 1px solid #eef0f4;
  line-height: 1.55;
}
.log-row:hover { background: #eef2f8; }

.log-time {
  flex-shrink: 0; color: #adb5bd; font-size: 11px; min-width: 88px;
}
.log-type {
  flex-shrink: 0; width: 50px; font-size: 10px; text-align: center;
  border-radius: 3px; padding: 0 3px;
  background: #e9ecef; color: #6c757d;
}
.type-thinking { color: #b85c00; background: #fdebd0; }
.type-tool     { color: #1a5fa8; background: #d6eaf8; }
.type-decision { color: #1a7a4e; background: #d5f5e3; }
.type-risk     { color: #8a6f00; background: #fef9e7; }
.type-error    { color: #c0392b; background: #fce4e4; }
.type-system   { color: #4a6741; background: #eafaf1; }

.log-msg {
  flex: 1; color: #495057; word-break: break-all; white-space: pre-wrap;
}
.thinking-msg { color: #b85c00; cursor: pointer; }
.thinking-msg.collapsed {
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block;
}
.log-empty { color: #adb5bd; text-align: center; padding: 40px; font-size: 12px; }

/* ---- Right panel ---- */
.ctrl-body { flex: 1; overflow-y: auto; padding: 8px 0; }

.wakeup-list { }
.wakeup-row  { display: flex; align-items: center; gap: 6px; padding: 7px 12px; border-bottom: 1px solid #f0f2f5; }
.wakeup-symbol { font-family: monospace; font-weight: 600; color: #303133; min-width: 64px; }
.wakeup-time { flex: 1; color: #909399; font-size: 11px; }

.hint-text { text-align: center; color: #c0c4cc; font-size: 12px; padding: 16px 0; }
</style>
