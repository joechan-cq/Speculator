import request from '@/utils/request'

/**
 * 获取 MCP Server 状态
 */
export function getMcpServersStatus() {
  return request({
    url: '/system/mcp/status',
    method: 'get'
  })
}
