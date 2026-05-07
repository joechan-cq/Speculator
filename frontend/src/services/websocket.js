/**
 * WebSocket 服务
 * 提供全局 WebSocket 连接和消息推送功能
 */

class WebSocketService {
  constructor() {
    this.ws = null
    this.url = null
    this.reconnectTimer = null
    this.heartbeatTimer = null
    this.listeners = new Map() // channel -> Set of callbacks
    this.reconnectAttempts = 0
    this.maxReconnectAttempts = 10
    this.reconnectDelay = 3000 // 3 秒
    this.heartbeatInterval = 30000 // 30 秒
    this.componentCount = 0 // 使用计数，避免单个组件销毁就断开
  }

  /**
   * 连接 WebSocket 服务器
   * @param {string} baseUrl - WebSocket 服务器地址
   * @param {string} clientId - 客户端 ID（可选）
   */
  connect(baseUrl, clientId = null) {
    // 注册组件
    this.componentCount++
    console.log(`📊 WebSocket 组件计数：${this.componentCount}`)
    
    // 如果已经连接，直接返回
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      console.log('✅ WebSocket 已连接，无需重复连接')
      return
    }
    
    // 移除 baseUrl 末尾的斜杠
    const cleanBaseUrl = baseUrl.replace(/\/$/, '')
    
    // 将 HTTP URL 转换为 WebSocket URL
    const wsUrl = cleanBaseUrl.replace('http://', 'ws://').replace('https://', 'wss://')
    this.url = clientId ? `${wsUrl}/ws?client_id=${clientId}` : `${wsUrl}/ws`

    console.log('🔌 正在连接 WebSocket:', this.url)

    try {
      this.ws = new WebSocket(this.url)

      this.ws.onopen = () => {
        console.log('✅ WebSocket 连接成功')
        this.reconnectAttempts = 0
        this.startHeartbeat()
        this.notifyListeners('connected', { type: 'system' })
      }

      this.ws.onclose = (event) => {
        console.log('❌ WebSocket 连接关闭:', event.code, event.reason)
        this.stopHeartbeat()
        this.notifyListeners('disconnected', { type: 'system', code: event.code })
        this.reconnect()
      }

      this.ws.onerror = (error) => {
        console.error('WebSocket 错误:', error)
        this.notifyListeners('error', { type: 'system', error })
      }

      this.ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data)
          console.log('📨 收到 WebSocket 消息:', message)
          this.handleMessage(message)
        } catch (error) {
          console.error('解析 WebSocket 消息失败:', error)
        }
      }
    } catch (error) {
      console.error('创建 WebSocket 连接失败:', error)
    }
  }

  /**
   * 断开 WebSocket 连接
   */
  disconnect() {
    this.componentCount--
    console.log(`📊 WebSocket 组件计数：${this.componentCount}`)
    
    // 只有当所有组件都销毁时，才真正断开连接
    if (this.componentCount <= 0) {
      console.log('🚫 所有组件已销毁，断开 WebSocket 连接')
      this.stopHeartbeat()
      if (this.reconnectTimer) {
        clearTimeout(this.reconnectTimer)
        this.reconnectTimer = null
      }
      if (this.ws) {
        this.ws.close()
        this.ws = null
      }
      this.listeners.clear()
      this.componentCount = 0
    } else {
      console.log(`✨ 仍有 ${this.componentCount} 个组件，保持 WebSocket 连接`)
    }
  }

  /**
   * 处理接收到的消息
   * @param {Object} message - 消息对象
   */
  handleMessage(message) {
    const { type, event, channel, data } = message

    if (type === 'event') {
      // 广播事件
      this.notifyListeners(event, data, channel)
    } else if (type === 'ack') {
      // 确认消息
      console.log('收到确认:', message)
    } else if (type === 'pong') {
      // 心跳响应
      console.log('❤️ 心跳响应')
    }
  }

  /**
   * 通知监听器
   * @param {string} eventType - 事件类型
   * @param {Object} data - 事件数据
   * @param {string} channel - 频道
   */
  notifyListeners(eventType, data, channel = null) {
    // 通知全局监听器
    const globalListeners = this.listeners.get('*')
    if (globalListeners) {
      globalListeners.forEach(callback => {
        try {
          callback({ eventType, data, channel })
        } catch (error) {
          console.error('WebSocket 监听器错误:', error)
        }
      })
    }

    // 通知频道特定监听器
    if (channel) {
      const channelListeners = this.listeners.get(channel)
      if (channelListeners) {
        channelListeners.forEach(callback => {
          try {
            callback({ eventType, data, channel })
          } catch (error) {
            console.error('WebSocket 监听器错误:', error)
          }
        })
      }
    }
  }

  /**
   * 订阅频道
   * @param {string} channel - 频道名称
   * @param {Function} callback - 回调函数
   */
  subscribe(channel, callback) {
    if (!this.listeners.has(channel)) {
      this.listeners.set(channel, new Set())
    }
    this.listeners.get(channel).add(callback)

    // 发送订阅消息到服务器
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({
        type: 'subscribe',
        channel
      }))
    }

    console.log(`📡 已订阅频道：${channel}`)

    // 返回取消订阅函数
    return () => this.unsubscribe(channel, callback)
  }

  /**
   * 取消订阅频道
   * @param {string} channel - 频道名称
   * @param {Function} callback - 回调函数
   */
  unsubscribe(channel, callback) {
    const channelListeners = this.listeners.get(channel)
    if (channelListeners) {
      channelListeners.delete(callback)
      if (channelListeners.size === 0) {
        this.listeners.delete(channel)
      }
    }

    // 发送取消订阅消息到服务器
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({
        type: 'unsubscribe',
        channel
      }))
    }

    console.log(`🚫 已取消订阅频道：${channel}`)
  }

  /**
   * 重新连接
   */
  reconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('🚫 WebSocket 重连次数已达上限')
      return
    }

    this.reconnectAttempts++
    const delay = this.reconnectDelay * this.reconnectAttempts

    console.log(`🔄 准备重连 WebSocket (${this.reconnectAttempts}/${this.maxReconnectAttempts})，延迟 ${delay}ms`)

    this.reconnectTimer = setTimeout(() => {
      console.log('🔄 正在重连 WebSocket...')
      // 重新构建基础 URL（不带参数）
      const baseUrl = this.url.split('?')[0].replace('/ws', '')
      const clientId = this.extractClientId()
      this.connect(baseUrl, clientId)
    }, delay)
  }

  /**
   * 从 URL 中提取客户端 ID
   */
  extractClientId() {
    if (!this.url) return null
    const url = new URL(this.url)
    return url.searchParams.get('client_id')
  }

  /**
   * 启动心跳
   */
  startHeartbeat() {
    this.stopHeartbeat()
    this.heartbeatTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({
          type: 'ping',
          timestamp: new Date().toISOString()
        }))
      }
    }, this.heartbeatInterval)
  }

  /**
   * 停止心跳
   */
  stopHeartbeat() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer)
      this.heartbeatTimer = null
    }
  }
}

// 导出单例
const wsService = new WebSocketService()
export default wsService
