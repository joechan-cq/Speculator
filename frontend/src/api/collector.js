import request from '@/utils/request'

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
