import request from '@/utils/request'

/**
 * 启动新闻采集服务
 */
export function startCollector(data) {
  return request({
    url: '/collector/start',
    method: 'post',
    data
  })
}

/**
 * 停止新闻采集服务
 */
export function stopCollector() {
  return request({
    url: '/collector/stop',
    method: 'post'
  })
}

/**
 * 立即执行采集
 */
export function collectNow(data) {
  return request({
    url: '/collector/collect-now',
    method: 'post',
    data
  })
}

/**
 * 获取服务状态
 */
export function getCollectorStatus() {
  return request({
    url: '/collector/status',
    method: 'get'
  })
}

/**
 * 获取任务状态
 */
export function getTaskStatus(taskId) {
  return request({
    url: `/collector/task/${taskId}`,
    method: 'get'
  })
}

/**
 * 更新服务配置
 */
export function updateCollectorConfig(data) {
  return request({
    url: '/collector/config',
    method: 'put',
    data
  })
}
