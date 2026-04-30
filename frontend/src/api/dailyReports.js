import request from '@/utils/request'

// 获取日报配置
export function getDailyReportConfig() {
  return request({
    url: '/daily-reports/config',
    method: 'get'
  })
}

// 更新日报配置
export function updateDailyReportConfig(data) {
  return request({
    url: '/daily-reports/config',
    method: 'put',
    data
  })
}

// 启用/禁用日报任务
export function toggleDailyReport(enabled) {
  return request({
    url: '/daily-reports/config/toggle',
    method: 'post',
    params: { enabled }
  })
}

// 手动触发生成日报
export function generateDailyReport() {
  return request({
    url: '/daily-reports/generate',
    method: 'post'
  })
}

// 获取日报列表
export function getDailyReports(params) {
  return request({
    url: '/daily-reports/reports',
    method: 'get',
    params
  })
}

// 获取日报详情
export function getDailyReport(id) {
  return request({
    url: `/daily-reports/reports/${id}`,
    method: 'get'
  })
}

// 获取执行日志
export function getDailyReportLogs(params) {
  return request({
    url: '/daily-reports/logs',
    method: 'get',
    params
  })
}
