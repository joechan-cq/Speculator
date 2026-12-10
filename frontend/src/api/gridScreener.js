import request from '@/utils/request'

/**
 * 获取网格候选股列表
 * @param {Object} params
 * @param {number} params.capital 资金规模
 * @param {boolean} params.exclude_bear 排除熊市期
 * @param {number} params.max_range_ratio 年内 high/low 比值上限
 * @param {number} params.max_30d_move 30 日累计涨跌上限 %
 * @param {number} params.top_n 返回数量
 * @param {boolean} params.force_refresh 强制重算
 * @param {boolean} params.fetch_prices 是否拉实时价
 */
export function getCandidates(params) {
  return request({
    url: '/grid-screener/candidates',
    method: 'get',
    params,
    timeout: 200000, // 200s，后端 180s 超时 + 20s buffer
  })
}

/**
 * 为单股生成网格参数
 */
export function getGridParams(data) {
  return request({
    url: '/grid-screener/grid-params',
    method: 'post',
    data,
    timeout: 30000,
  })
}
