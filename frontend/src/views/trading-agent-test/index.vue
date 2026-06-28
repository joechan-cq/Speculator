<template>
  <div class="p-4 flex flex-col gap-3 overflow-hidden text-[13px]" style="height: calc(100vh - 56px)">

    <!-- Top bar -->
    <div class="flex items-center gap-4 px-4 py-2.5 rounded-xl border border-border bg-card flex-shrink-0">
      <div class="flex items-center min-w-[120px]">
        <span class="text-sm font-semibold">交易服务</span>
        <Badge :variant="statusTag" class="ml-2">{{ statusLabel }}</Badge>
      </div>
      <div class="flex gap-2 flex-1 justify-center">
        <Button variant="success" :disabled="serviceRunning" @click="startTrading" class="w-[120px]">启动</Button>
        <Button variant="destructive" :disabled="!serviceRunning" @click="stopTrading" class="w-[120px]">停止</Button>
      </div>
      <div class="flex gap-1.5">
        <Button size="sm" variant="outline" @click="openDbViewer">数据库</Button>
        <Button size="sm" variant="outline" @click="clearData('logs')">清除日志</Button>
        <Button size="sm" variant="outline" @click="clearData('decisions')">清除决策</Button>
        <Button size="sm" variant="destructive" @click="showResetDialog = true">重置 Agent</Button>
      </div>

      <!-- 重置确认 Dialog -->
      <Dialog v-model="showResetDialog">
        <DialogContent class="max-w-sm">
          <DialogHeader>
            <DialogTitle>重置 Agent 状态</DialogTitle>
            <DialogDescription>
              将清空所有决策记录、订单、盈亏快照、唤醒任务和日志，Agent 下次启动时从零开始。此操作不可撤销。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" @click="showResetDialog = false">取消</Button>
            <Button variant="destructive" :loading="resetting" @click="resetAgent">确认重置</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>

    <!-- Main content -->
    <div class="flex flex-1 overflow-hidden rounded-xl border border-border">

      <!-- Left: Device + Video -->
      <div class="flex flex-col overflow-hidden w-[300px] min-w-[240px] border-r border-border bg-background">
        <div class="flex items-center justify-between px-3 py-2 border-b border-border bg-muted/30 flex-shrink-0">
          <span class="text-[13px] font-semibold">设备</span>
          <Button size="sm" variant="outline" :loading="loadingDevices" @click="refreshDevices">刷新</Button>
        </div>

        <!-- Device list -->
        <div class="flex-shrink-0 max-h-[120px] overflow-y-auto border-b border-border">
          <div
            v-for="d in devices"
            :key="d.serial"
            :class="['flex items-center gap-2 px-3 py-1.5 cursor-pointer transition-colors', selectedSerial === d.serial ? 'bg-primary/10' : 'hover:bg-muted/50']"
            @click="selectedSerial = d.serial"
          >
            <Monitor class="w-3.5 h-3.5 text-muted-foreground flex-shrink-0" />
            <span class="font-mono text-xs flex-1">{{ d.serial }}</span>
            <Badge variant="secondary" class="text-xs">{{ d.state }}</Badge>
          </div>
          <div v-if="!loadingDevices && devices.length === 0" class="text-center text-muted-foreground text-xs py-4">未检测到 ADB 设备</div>
        </div>

        <!-- Connect / disconnect bar -->
        <div class="px-3 py-2 border-b border-border flex-shrink-0">
          <template v-if="!deviceConnected">
            <Button variant="default" size="sm" :disabled="!selectedSerial" :loading="connecting" @click="connectDevice" class="w-full">连接设备</Button>
          </template>
          <template v-else>
            <div class="flex items-center gap-2 w-full">
              <Badge variant="success" class="font-mono text-xs max-w-[130px] overflow-hidden text-ellipsis whitespace-nowrap">{{ connectedSerial }}</Badge>
              <Button size="sm" variant="destructive" class="ml-auto" @click="disconnectDevice">断开</Button>
            </div>
          </template>
        </div>

        <!-- Video -->
        <div class="flex-1 relative bg-[#111] flex items-center justify-center overflow-hidden min-h-0">
          <canvas ref="videoCanvas" class="max-w-full max-h-full object-contain" :class="videoReady ? 'block' : 'hidden'" />
          <div v-if="!videoReady" class="flex flex-col items-center gap-2.5 text-[#888] text-xs">
            <template v-if="videoActive">
              <Loader2 class="w-8 h-8 text-blue-500 animate-spin" />
              <span>等待视频流...</span>
            </template>
            <template v-else>
              <Video class="w-8 h-8 text-[#c0c4cc]" />
              <span>连接设备后可查看屏幕</span>
            </template>
          </div>
          <div v-if="!webCodecsSupported" class="absolute bottom-1.5 left-0 right-0 text-center text-[11px] text-yellow-400 bg-black/50 py-0.5 px-1">
            浏览器不支持 WebCodecs（需 Chrome 94+）
          </div>
        </div>
      </div>

      <!-- Middle: Logs -->
      <div class="flex flex-col flex-1 overflow-hidden border-r border-border bg-background">
        <div class="flex items-center justify-between px-3 py-2 border-b border-border bg-muted/30 flex-shrink-0">
          <span class="text-[13px] font-semibold">运行日志</span>
          <div class="flex items-center gap-2">
            <div class="flex items-center gap-1.5">
              <Switch v-model="autoScroll" />
              <span class="text-xs text-muted-foreground">自动滚动</span>
            </div>
            <Button size="sm" variant="outline" @click="scrollToBottom">底部</Button>
          </div>
        </div>

        <!-- Filter tabs -->
        <div class="flex flex-wrap gap-1 px-2.5 py-1.5 border-b border-border bg-muted/20 flex-shrink-0">
          <span
            v-for="f in logFilters"
            :key="f.key"
            :class="getFilterChipClass(f.key)"
            @click="toggleFilter(f.key)"
          >{{ f.label }}</span>
        </div>

        <!-- Log entries -->
        <div class="flex-1 overflow-y-auto bg-[#f8f9fb] dark:bg-neutral-900 font-mono text-xs py-0.5" ref="logBody">
          <div
            v-for="(log, idx) in filteredLogs"
            :key="idx"
            class="flex items-baseline gap-1.5 px-2.5 py-0.5 border-b border-[#eef0f4] dark:border-neutral-800 hover:bg-[#eef2f8] dark:hover:bg-neutral-800 leading-[1.55]"
          >
            <span class="flex-shrink-0 text-[#adb5bd] text-[11px] min-w-[88px]">{{ fmtTime(log.time) }}</span>
            <span :class="getLogTypeClass(log.type)">{{ log.type }}</span>
            <span
              v-if="log.type === 'thinking'"
              :class="['flex-1 text-[#b85c00] break-all whitespace-pre-wrap word-break-all cursor-pointer', collapsed.has(idx) ? 'whitespace-nowrap overflow-hidden text-ellipsis block' : '']"
              @click="toggleCollapse(idx)"
            >{{ log.message }}</span>
            <span v-else class="flex-1 text-[#495057] dark:text-neutral-300 break-all whitespace-pre-wrap">{{ log.message }}</span>
          </div>
          <div v-if="filteredLogs.length === 0" class="text-center text-[#adb5bd] text-xs py-10">暂无日志</div>
        </div>
      </div>

      <!-- Right: Wakeup tasks -->
      <div class="flex flex-col overflow-hidden w-[220px] min-w-[180px] bg-background">
        <div class="flex items-center justify-between px-3 py-2 border-b border-border bg-muted/30 flex-shrink-0">
          <span class="text-[13px] font-semibold">唤醒任务</span>
          <Badge variant="secondary">{{ wakeupTasks.length }}</Badge>
        </div>
        <div class="flex-1 overflow-y-auto py-1">
          <div v-for="t in wakeupTasks" :key="t.task_id" class="group flex items-center gap-1.5 px-3 py-1.5 border-b border-[#f0f2f5] dark:border-neutral-800 hover:bg-muted/30">
            <span class="font-mono font-semibold text-foreground min-w-[64px]">{{ t.symbol || '—' }}</span>
            <span class="flex-1 text-muted-foreground text-[11px]">{{ fmtWakeup(t.scheduled_time) }}</span>
            <Badge :variant="t.status === 'running' ? 'warning' : 'secondary'" class="text-xs shrink-0">{{ t.status }}</Badge>
            <button
              class="opacity-0 group-hover:opacity-100 ml-1 text-muted-foreground hover:text-destructive transition-opacity"
              title="删除任务"
              @click="deleteWakeupTask(t.task_id)"
            >
              <svg xmlns="http://www.w3.org/2000/svg" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/></svg>
            </button>
          </div>
          <div v-if="wakeupTasks.length === 0" class="text-center text-muted-foreground text-xs py-4">无待执行唤醒任务</div>
        </div>
      </div>

    </div>
  </div>

  <!-- DB Viewer Dialog（自定义 div，不用 DialogContent 避免样式冲突） -->
  <Dialog v-model="showDbDialog">
    <div class="relative z-50 flex flex-col bg-background border border-border rounded-xl shadow-xl overflow-hidden"
         style="width: min(92vw, 1200px); height: 78vh;">
      <!-- Header: title + tabs + close -->
      <div class="flex items-center border-b border-border flex-shrink-0 px-4 bg-background">
        <span class="text-sm font-semibold whitespace-nowrap pr-4 py-3 border-r border-border mr-2">数据库</span>
        <div class="flex flex-1 overflow-x-auto" style="scrollbar-width:none">
          <button
            v-for="t in dbTables" :key="t.key"
            :class="['px-3 py-3 text-xs font-medium border-b-2 -mb-px whitespace-nowrap transition-colors flex-shrink-0',
              dbActiveTable === t.key ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground']"
            @click="switchDbTable(t.key)"
          >{{ t.label }}</button>
        </div>
        <button class="flex-shrink-0 pl-4 py-3 text-muted-foreground hover:text-foreground text-xl leading-none" @click="showDbDialog = false">×</button>
      </div>
      <!-- Content -->
      <div class="flex-1 overflow-auto min-h-0">
        <div v-if="dbLoading" class="flex items-center justify-center h-full text-muted-foreground text-sm">加载中...</div>
        <!-- Chart 视图（仅 pnl_snapshots） -->
        <div v-else-if="dbViewMode === 'chart' && dbActiveTable === 'pnl_snapshots'" class="p-4" style="height: 100%">
          <div ref="pnlChartRef" style="width: 100%; height: 100%; min-height: 400px"></div>
        </div>
        <!-- 表格视图 -->
        <div v-else-if="dbRows.length === 0" class="flex items-center justify-center h-full text-muted-foreground text-sm">暂无数据</div>
        <table v-else class="text-xs border-collapse" style="width: max-content; min-width: 100%">
          <thead class="sticky top-0 z-10">
            <tr>
              <th v-for="col in dbColumns" :key="col"
                  class="px-3 py-2 text-left font-medium text-muted-foreground border-b border-border whitespace-nowrap bg-muted/80 backdrop-blur">
                {{ col }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in dbRows" :key="i"
                :class="['border-b border-border hover:bg-muted/20', dbActiveTable === 'daily_summaries' ? 'cursor-pointer' : '']"
                @click="dbActiveTable === 'daily_summaries' && openRowDetail(row)">
              <td v-for="col in dbColumns" :key="col"
                  class="px-3 py-1.5 whitespace-nowrap font-mono text-[11px] max-w-[300px] truncate"
                  :title="String(row[col] ?? '')">
                {{ formatCellValue(row[col]) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <!-- Footer: chart toggle + pagination -->
      <div class="flex items-center justify-between flex-shrink-0 px-4 py-2 border-t border-border text-xs text-muted-foreground bg-muted/20">
        <div class="flex items-center gap-2">
          <button
            v-if="dbActiveTable === 'pnl_snapshots'"
            :class="['p-1.5 rounded transition-colors', dbViewMode === 'chart' ? 'bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-muted hover:text-foreground']"
            :title="dbViewMode === 'chart' ? '切换到表格视图' : '切换到折线图视图'"
            @click="toggleChartView"
          >
            <TrendingUp class="w-4 h-4" />
          </button>
          <span>共 {{ dbTotal }} 条</span>
        </div>
        <div v-if="dbViewMode === 'table'" class="flex items-center gap-1.5">
          <Button size="sm" variant="outline" :disabled="dbPage <= 1" @click="dbPage--; loadDbTable()">上一页</Button>
          <span class="px-2">第 {{ dbPage }} / {{ Math.ceil(dbTotal / dbPageSize) || 1 }} 页</span>
          <Button size="sm" variant="outline" :disabled="dbPage * dbPageSize >= dbTotal" @click="dbPage++; loadDbTable()">下一页</Button>
        </div>
      </div>
    </div>
  </Dialog>

  <!-- 每日总结详情弹窗 -->
  <Dialog v-model="showSummaryDetail">
    <div class="relative z-50 flex flex-col bg-background border border-border rounded-xl shadow-xl overflow-hidden"
         style="width: min(85vw, 800px); max-height: 80vh;">
      <div class="flex items-center justify-between px-4 py-3 border-b border-border flex-shrink-0">
        <span class="text-sm font-semibold">每日总结：{{ summaryDetail?.date || '—' }}</span>
        <button class="text-muted-foreground hover:text-foreground text-xl leading-none" @click="showSummaryDetail = false">×</button>
      </div>
      <div class="flex-1 overflow-auto p-5 space-y-4 text-sm" v-if="summaryDetail">
        <!-- 关键指标 -->
        <div class="grid grid-cols-3 gap-3">
          <div class="p-3 rounded-md bg-muted/30 border border-border">
            <div class="text-xs text-muted-foreground mb-1">当日盈亏</div>
            <div :class="['text-base font-bold', (summaryDetail.total_pnl_amount ?? 0) >= 0 ? 'text-green-600' : 'text-red-600']">
              {{ formatPnlAmount(summaryDetail.total_pnl_amount) }}
              <span class="text-xs ml-1">({{ formatPnlPct(summaryDetail.total_pnl_pct) }})</span>
            </div>
          </div>
          <div class="p-3 rounded-md bg-muted/30 border border-border">
            <div class="text-xs text-muted-foreground mb-1">总资产</div>
            <div class="text-base font-bold tabular-nums">{{ formatAmount(summaryDetail.total_assets) }}</div>
          </div>
          <div class="p-3 rounded-md bg-muted/30 border border-border">
            <div class="text-xs text-muted-foreground mb-1">持仓 / 交易</div>
            <div class="text-base font-bold">
              {{ summaryDetail.position_count ?? 0 }} 只
              <span class="text-xs text-muted-foreground ml-1">买{{ summaryDetail.buy_count ?? 0 }} / 卖{{ summaryDetail.sell_count ?? 0 }}</span>
            </div>
          </div>
        </div>
        <!-- 持仓情况 -->
        <div v-if="summaryDetail.position_summary">
          <div class="text-xs font-semibold text-muted-foreground mb-1.5">📦 持仓情况</div>
          <div class="p-3 rounded-md bg-muted/20 border border-border whitespace-pre-wrap text-xs leading-relaxed">{{ summaryDetail.position_summary }}</div>
        </div>
        <!-- 交易记录 -->
        <div v-if="summaryDetail.trade_summary">
          <div class="text-xs font-semibold text-muted-foreground mb-1.5">💱 交易记录</div>
          <div class="p-3 rounded-md bg-muted/20 border border-border whitespace-pre-wrap text-xs leading-relaxed">{{ summaryDetail.trade_summary }}</div>
        </div>
        <!-- 策略反思 -->
        <div v-if="summaryDetail.reflection">
          <div class="text-xs font-semibold text-muted-foreground mb-1.5">🤔 策略反思</div>
          <div class="p-3 rounded-md bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-900 whitespace-pre-wrap text-xs leading-relaxed">{{ summaryDetail.reflection }}</div>
        </div>
        <!-- 元数据 -->
        <div class="text-[11px] text-muted-foreground pt-2 border-t border-border">
          ID: {{ summaryDetail.summary_id }} · 生成时间: {{ summaryDetail.timestamp }}
        </div>
      </div>
    </div>
  </Dialog>

</template>

<script setup>
import { ref, computed, reactive, onMounted, onUnmounted, onBeforeUnmount, nextTick, watch } from 'vue'
import { Monitor, Video, Loader2, TrendingUp } from 'lucide-vue-next'
import * as echarts from 'echarts'
import { Button, Badge, Switch, Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui'
import { useToast } from '@/components/ui/use-toast.js'
import request from '@/utils/request'

const { toast } = useToast()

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
  if (!selectedSerial.value || connecting.value) return
  connecting.value = true
  stopVideo()  // clean up any previous session
  try {
    const res = await request({
      url: '/trading/device/connect',
      method: 'post',
      data: { serial: selectedSerial.value },
    })
    if (res.success) {
      deviceConnected.value = true
      connectedSerial.value = selectedSerial.value
      toast({ title: '设备已连接' })
      startVideo()
    } else {
      toast({ title: res.error || '连接失败', variant: 'destructive' })
    }
  } catch (e) {
    toast({ title: e.message || '连接失败', variant: 'destructive' })
  } finally {
    connecting.value = false
  }
}

async function disconnectDevice() {
  // Stop video first so the WebSocket closes cleanly before the backend tears down
  stopVideo()
  deviceConnected.value = false
  connectedSerial.value = null
  try {
    await request({ url: '/trading/device/disconnect', method: 'post' })
  } catch {}
}

// Mark device as disconnected and stop video — called from multiple error paths
function handleDeviceDisconnect(reason) {
  if (reason) toast({ title: reason, variant: 'destructive' })
  stopVideo()
  deviceConnected.value = false
  connectedSerial.value = null
}

// ---- Video (WebCodecs H.264 decoder) ----
const videoCanvas = ref(null)
const videoActive = ref(false)   // true while WebSocket is open
const videoReady = ref(false)    // true once first frame is rendered
const webCodecsSupported = ref(typeof VideoDecoder !== 'undefined')

let videoWs = null
let decoder = null
let ctx2d = null
// H.264 decoder state
let _configured = false
let _videoWidth = 720
let _videoHeight = 1280
let _spsNal = null   // raw SPS bytes (without start code)
let _ppsNal = null   // raw PPS bytes (without start code)
let _frameTs = 0     // synthetic monotonic PTS (microseconds)

function startVideo() {
  if (!webCodecsSupported.value) {
    toast({ title: '需要 Chrome 94+ 才能解码视频', variant: 'warning' })
    return
  }

  // Always clean up previous session before starting a new one
  _teardownVideo()

  _configured = false
  _videoWidth = 720
  _videoHeight = 1280
  _spsNal = null
  _ppsNal = null
  _frameTs = 0
  // Mark active synchronously so the deviceConnected watcher's !videoActive guard
  // prevents a second startVideo() call before the WebSocket onopen fires.
  videoActive.value = true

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
    error(e) {
      console.warn('[video] VideoDecoder error:', e)
      _configured = false
    },
  })

  videoWs = new WebSocket(wsUrl('/api/trading/video'))
  videoWs.binaryType = 'arraybuffer'

  videoWs.onopen = () => {
    // videoActive is already set to true synchronously in startVideo()
  }

  videoWs.onmessage = ev => {
    if (typeof ev.data === 'string') {
      // JSON control message
      let msg
      try { msg = JSON.parse(ev.data) } catch { return }

      if (msg.type === 'meta') {
        if (msg.width) _videoWidth = msg.width
        if (msg.height) _videoHeight = msg.height
      } else if (msg.type === 'error') {
        // Server-side stream error (e.g. device unplugged)
        handleDeviceDisconnect(msg.message || '视频流已断开')
      }
      // 'ping' and unknown types: ignore
      return
    }

    // Binary data → H.264 frame
    feedFrame(new Uint8Array(ev.data))
  }

  videoWs.onclose = ev => {
    // Only show a toast for unexpected closes (not triggered by stopVideo / handleDeviceDisconnect)
    if (videoActive.value) {
      toast({ title: '视频连接已断开', variant: 'destructive' })
      deviceConnected.value = false
      connectedSerial.value = null
    }
    videoActive.value = false
    videoReady.value = false
  }

  videoWs.onerror = () => {
    // onerror is always followed by onclose; only show toast if still active
    if (videoActive.value) {
      toast({ title: '视频连接失败', variant: 'destructive' })
    }
  }
}

function stopVideo() {
  // Close WebSocket — will trigger onclose, but videoActive is already false so no toast
  videoActive.value = false
  videoReady.value = false
  if (videoWs) {
    videoWs.onclose = null  // suppress the onclose toast
    videoWs.onerror = null
    videoWs.onmessage = null
    videoWs.close()
    videoWs = null
  }
  _teardownVideo()
}

function _teardownVideo() {
  try { decoder?.close() } catch {}
  decoder = null
  if (ctx2d && videoCanvas.value) {
    ctx2d.clearRect(0, 0, videoCanvas.value.width, videoCanvas.value.height)
  }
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
    // Start video if it isn't already running (e.g. page reload while connected)
    if (!videoActive.value) startVideo()
  } else {
    // Device disconnected — always clean up video (stopVideo is idempotent)
    stopVideo()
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
let logWsUnmounted = false
let logWsRetryTimer = null

function startLogStream() {
  if (logWsUnmounted) return
  clearTimeout(logWsRetryTimer)
  logWs?.close()
  logWs = new WebSocket(wsUrl('/api/trading/logs/stream'))
  logWs.onmessage = ev => {
    try {
      const log = JSON.parse(ev.data)
      if (log.type === 'ping') return  // server keepalive, ignore
      logs.value.push(log)
      if (logs.value.length > 500) logs.value.splice(0, logs.value.length - 500)
      if (autoScroll.value) scrollToBottom()
    } catch {}
  }
  logWs.onclose = () => {
    if (!logWsUnmounted) {
      logWsRetryTimer = setTimeout(startLogStream, 3000)
    }
  }
  logWs.onerror = () => logWs?.close()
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
const showResetDialog = ref(false)
const resetting = ref(false)
let statusTimer = null

const statusLabel = computed(() => ({ idle:'空闲', running:'运行中', completed:'已完成', error:'异常' }[serviceStatus.value] || serviceStatus.value))
const statusTag = computed(() => ({ idle:'secondary', running:'success', completed:'default', error:'destructive' }[serviceStatus.value] || 'secondary'))

async function fetchStatus() {
  const res = await request({ url: '/trading/status', method: 'get' })
  const d = res.data || {}
  serviceRunning.value = !!d.service_running
  serviceStatus.value = d.service_status || 'idle'
  wakeupTasks.value = d.wakeup_tasks || []
  if (d.device_connected && !deviceConnected.value) {
    deviceConnected.value = true
    connectedSerial.value = d.device_serial || null
  } else if (!d.device_connected && deviceConnected.value) {
    deviceConnected.value = false
    connectedSerial.value = null
  }
}

async function startTrading() {
  try {
    const res = await request({ url: '/trading/start', method: 'post', data: {} })
    if (res.success) { serviceRunning.value = true; serviceStatus.value = 'running'; toast({ title: '已启动' }) }
    else toast({ title: res.error || '启动失败', variant: 'destructive' })
  } catch (e) { toast({ title: e.message || '启动失败', variant: 'destructive' }) }
}

async function stopTrading() {
  await request({ url: '/trading/stop', method: 'post' }).catch(() => {})
  serviceRunning.value = false; serviceStatus.value = 'idle'
  toast({ title: '已停止' })
}

async function clearData(scope) {
  const labels = { logs:'日志', decisions:'决策记录', all:'全部数据' }
  if (!confirm(`确认清除${labels[scope]}？`)) return
  await request({ url: `/trading/history?scope=${scope}`, method: 'delete' }).catch(() => {})
  if (scope !== 'decisions') logs.value = []
  toast({ title: '已清除' })
}

async function deleteWakeupTask(taskId) {
  try {
    await request({ url: `/trading/wakeup/${taskId}`, method: 'delete' })
    await fetchStatus()
    toast({ title: '唤醒任务已删除' })
  } catch (e) {
    toast({ title: '删除失败：' + (e.message || '未知错误'), variant: 'destructive' })
  }
}

async function resetAgent() {
  resetting.value = true
  try {
    await request({ url: '/trading/reset', method: 'post' })
    logs.value = []
    wakeupTasks.value = []
    toast({ title: 'Agent 已重置，下次启动将从零开始' })
    showResetDialog.value = false
  } catch (e) {
    toast({ title: '重置失败', description: e.message, variant: 'destructive' })
  } finally {
    resetting.value = false
  }
}

function fmtWakeup(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${(d.getMonth()+1).toString().padStart(2,'0')}-${d.getDate().toString().padStart(2,'0')} ` +
    d.toLocaleTimeString('zh-CN', { hour12:false, hour:'2-digit', minute:'2-digit' })
}

// ---- Styling helpers ----
function getFilterChipClass(key) {
  const isActive = activeFilters.has(key)
  const base = 'px-2.5 py-0.5 rounded-full cursor-pointer text-[11px] border select-none transition-all'
  if (!isActive) return `${base} border-border text-muted-foreground bg-background`
  const activeMap = {
    all: 'border-border bg-muted/50 text-foreground',
    thinking: 'border-yellow-400 bg-yellow-50 text-yellow-800 dark:bg-yellow-950/50 dark:text-yellow-300',
    tool: 'border-blue-400 bg-blue-50 text-blue-800 dark:bg-blue-950/50 dark:text-blue-300',
    decision: 'border-green-400 bg-green-50 text-green-800 dark:bg-green-950/50 dark:text-green-300',
    risk: 'border-orange-400 bg-orange-50 text-orange-800 dark:bg-orange-950/50 dark:text-orange-300',
    error: 'border-red-400 bg-red-50 text-red-800 dark:bg-red-950/50 dark:text-red-300',
    system: 'border-gray-400 bg-gray-50 text-gray-700 dark:bg-gray-800 dark:text-gray-300',
  }
  return `${base} ${activeMap[key] || 'border-border bg-muted text-foreground'}`
}

function getLogTypeClass(type) {
  const base = 'flex-shrink-0 w-[50px] text-[10px] text-center rounded px-0.5'
  const map = {
    thinking: `${base} text-[#b85c00] bg-[#fdebd0]`,
    tool: `${base} text-[#1a5fa8] bg-[#d6eaf8]`,
    decision: `${base} text-[#1a7a4e] bg-[#d5f5e3]`,
    risk: `${base} text-[#8a6f00] bg-[#fef9e7]`,
    error: `${base} text-[#c0392b] bg-[#fce4e4]`,
    system: `${base} text-[#4a6741] bg-[#eafaf1]`,
  }
  return map[type] || `${base} text-[#6c757d] bg-[#e9ecef]`
}

// ---- DB Viewer ----
const showDbDialog = ref(false)
const dbLoading = ref(false)
const dbActiveTable = ref('decisions')
const dbRows = ref([])
const dbColumns = ref([])
const dbTotal = ref(0)
const dbPage = ref(1)
const dbPageSize = 50
const dbViewMode = ref('table')   // 'table' | 'chart'
const pnlChartRef = ref(null)
let pnlChartInstance = null

// 每日总结详情
const showSummaryDetail = ref(false)
const summaryDetail = ref(null)

function openRowDetail(row) {
  summaryDetail.value = row
  showSummaryDetail.value = true
}

function formatCellValue(v) {
  if (v === null || v === undefined) return '—'
  const s = String(v)
  // 长文本字段在表格里截断显示
  return s.length > 60 ? s.slice(0, 60) + '…' : s
}

function formatPnlAmount(v) {
  if (v === null || v === undefined) return '—'
  const num = Number(v)
  return (num >= 0 ? '+' : '') + num.toFixed(2) + ' 元'
}

function formatPnlPct(v) {
  if (v === null || v === undefined) return '—'
  const num = Number(v) * 100
  return (num >= 0 ? '+' : '') + num.toFixed(2) + '%'
}

function formatAmount(v) {
  if (v === null || v === undefined) return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

const dbTables = [
  { key: 'decisions',        label: '决策记录' },
  { key: 'order_statuses',   label: '订单状态' },
  { key: 'pnl_snapshots',    label: '盈亏快照' },
  { key: 'pnl_positions',    label: '持仓明细' },
  { key: 'wakeup_tasks',     label: '唤醒任务' },
  { key: 'risk_validations', label: '风控记录' },
  { key: 'daily_summaries',  label: '每日总结' },
]

async function loadDbTable() {
  dbLoading.value = true
  try {
    const res = await request({
      url: `/trading/db/${dbActiveTable.value}`,
      method: 'get',
      params: { limit: dbPageSize, offset: (dbPage.value - 1) * dbPageSize },
    })
    dbTotal.value = res.total || 0
    dbRows.value = res.rows || []
    dbColumns.value = dbRows.value.length > 0 ? Object.keys(dbRows.value[0]) : []
  } catch (e) {
    toast({ title: '查询失败：' + (e.message || '未知错误'), variant: 'destructive' })
  } finally {
    dbLoading.value = false
  }
}

function switchDbTable(key) {
  dbActiveTable.value = key
  dbPage.value = 1
  // 切换表时若新表不是 pnl_snapshots，自动退回表格视图
  if (key !== 'pnl_snapshots') dbViewMode.value = 'table'
  loadDbTable()
}

function openDbViewer() {
  showDbDialog.value = true
  dbPage.value = 1
  loadDbTable()
}

async function toggleChartView() {
  if (dbViewMode.value === 'chart') {
    dbViewMode.value = 'table'
    return
  }
  dbViewMode.value = 'chart'
  // 切到图表视图：拉全量数据并渲染
  await loadPnlChart()
}

async function loadPnlChart() {
  try {
    // 一次性拉 500 条快照（覆盖较长时间窗口），按日期聚合
    const res = await request({
      url: '/trading/db/pnl_snapshots',
      method: 'get',
      params: { limit: 500, offset: 0 },
    })
    const raw = (res.rows || []).slice().reverse()  // 后端倒序 → 翻为时间正序
    // 按日期分组，每日取最后一条记录
    const byDay = new Map()
    for (const r of raw) {
      const day = (r.timestamp || '').slice(0, 10)
      if (day) byDay.set(day, r)  // 后写覆盖前面，最终保留当日最后一条
    }
    const rows = Array.from(byDay.values())
    // 等 DOM 切到 chart 视图后再渲染
    await nextTick()
    await nextTick()
    renderPnlChart(rows)
  } catch (e) {
    toast({ title: '加载图表失败：' + (e.message || '未知错误'), variant: 'destructive' })
  }
}

function renderPnlChart(rows) {
  const el = pnlChartRef.value
  if (!el) return
  // 容器还未布局完成时延迟一帧重试，避免 echarts 在 0×0 容器上初始化
  if (el.clientWidth === 0 || el.clientHeight === 0) {
    requestAnimationFrame(() => renderPnlChart(rows))
    return
  }
  if (pnlChartInstance) pnlChartInstance.dispose()
  pnlChartInstance = echarts.init(el)

  const dates = rows.map(r => (r.timestamp || '').slice(0, 10))
  const pnlAmounts = rows.map(r => Number(r.total_pnl_amount ?? 0))
  const pnlPcts = rows.map(r => Number(((r.total_pnl_pct ?? 0) * 100).toFixed(2)))

  pnlChartInstance.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
    legend: { data: ['总盈亏（元）', '盈亏率（%）'], top: 8 },
    grid: { left: 60, right: 60, top: 45, bottom: 50 },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { fontSize: 10, rotate: 30 },
    },
    yAxis: [
      { type: 'value', name: '金额（元）', position: 'left', axisLabel: { fontSize: 10 } },
      { type: 'value', name: '盈亏率（%）', position: 'right', axisLabel: { formatter: '{value}%', fontSize: 10 } },
    ],
    series: [
      {
        name: '总盈亏（元）',
        type: 'line',
        smooth: true,
        data: pnlAmounts,
        itemStyle: { color: '#3b82f6' },
        areaStyle: { opacity: 0.15 },
        markLine: { data: [{ yAxis: 0, lineStyle: { color: '#9ca3af', type: 'dashed' } }], symbol: 'none' },
      },
      {
        name: '盈亏率（%）',
        type: 'line',
        smooth: true,
        yAxisIndex: 1,
        data: pnlPcts,
        itemStyle: { color: '#ef4444' },
      },
    ],
  })
}

// ---- Lifecycle ----
onMounted(async () => {
  // 等后端就绪再初始化，最多重试 20 次（每次间隔 1s）
  for (let i = 0; i < 20; i++) {
    try {
      await Promise.all([refreshDevices(), fetchStatus()])
      break
    } catch {
      await new Promise(r => setTimeout(r, 1000))
    }
  }
  startLogStream()  // WebSocket 会先推历史日志再推实时更新，无需单独 REST 预取
  statusTimer = setInterval(async () => { try { await fetchStatus() } catch {} }, 5000)
})

onBeforeUnmount(() => {
  // 提前关闭所有 Dialog，防止 Teleport 的 dialog-fade 离场动画（200ms）
  // 比父组件的 fade 动画（150ms）更长，导致 transition 状态机卡死
  showDbDialog.value = false
  showResetDialog.value = false
  showSummaryDetail.value = false
  // 清理 echarts 实例
  if (pnlChartInstance) { pnlChartInstance.dispose(); pnlChartInstance = null }
})

onUnmounted(() => {
  logWsUnmounted = true
  clearInterval(statusTimer)
  clearTimeout(logWsRetryTimer)
  logWs?.close(); logWs = null
  stopVideo()
})
</script>
