import request from '@/utils/request'

export function triggerKlineUpdate() {
  return request({ url: '/kline/update', method: 'post' })
}

export function getKlineProgress() {
  return request({ url: '/kline/progress', method: 'get' })
}

export function listKlineStocks(q = '', limit = 500) {
  return request({ url: '/kline/stocks', method: 'get', params: { q, limit } })
}

export function getKlineBySymbol(symbol, days = 30) {
  return request({ url: `/kline/${symbol}`, method: 'get', params: { days } })
}

export function getValuationBySymbol(symbol) {
  return request({ url: `/kline/${symbol}/valuation`, method: 'get' })
}

export function getBlockTradeBySymbol(symbol) {
  return request({ url: `/kline/${symbol}/block_trade`, method: 'get' })
}
