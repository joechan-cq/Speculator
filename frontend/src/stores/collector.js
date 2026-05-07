import { defineStore } from 'pinia'
import { getCollectorStatus } from '@/api/collector'

export const useCollectorStore = defineStore('collector', {
  state: () => ({
    status: {
      service: 'collector',
      status: 'stopped',
      started_at: null,
      last_run: null,
      next_run: null,
      total_runs: 0,
      total_errors: 0,
      last_error: null,
      schedule_enabled: false,
      schedule_interval: 1,
      stock_codes: [],
      config: {},
      stats: {}
    },
    websocket: null
  }),

  getters: {
    isRunning: (state) => state.status.status === 'running',
    uptime: (state) => state.status.uptime || '-',
    totalNewsCollected: (state) => state.status.stats?.total_news_collected || 0
  },

  actions: {
    async fetchStatus() {
      try {
        const data = await getCollectorStatus()
        this.status = data
      } catch (error) {
        console.error('获取状态失败:', error)
      }
    },

    connectWebSocket() {
      const wsUrl = `ws://${window.location.host}/ws/status`
      this.websocket = new WebSocket(wsUrl)

      this.websocket.onopen = () => {
        console.log('WebSocket 连接已建立')
        // 每秒发送心跳
        setInterval(() => {
          if (this.websocket.readyState === WebSocket.OPEN) {
            this.websocket.send('ping')
          }
        }, 30000)
      }

      this.websocket.onmessage = (event) => {
        const data = JSON.parse(event.data)
        if (data.type === 'status_update') {
          // 更新状态
          if (data.data.service === 'collector') {
            this.fetchStatus()
          }
        } else if (data.type === 'pong') {
          // 心跳响应
          console.log('心跳响应')
        }
      }

      this.websocket.onerror = (error) => {
        console.error('WebSocket 错误:', error)
      }

      this.websocket.onclose = () => {
        console.log('WebSocket 连接已关闭，3 秒后重连...')
        setTimeout(() => {
          this.connectWebSocket()
        }, 3000)
      }
    },

    disconnectWebSocket() {
      if (this.websocket) {
        this.websocket.close()
        this.websocket = null
      }
    }
  }
})
