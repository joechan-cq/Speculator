import { createRouter, createWebHistory } from 'vue-router'
import Layout from '@/layout/index.vue'

const routes = [
  {
    path: '/',
    component: Layout,
    redirect: '/monitor',
    children: [
      {
        path: '/monitor',
        name: 'Monitor',
        component: () => import('@/views/monitor/index.vue'),
        meta: { title: '系统状态', icon: 'Monitor' }
      },
      {
        path: '/collector-tasks',
        name: 'CollectorTasks',
        component: () => import('@/views/collector-tasks/index.vue'),
        meta: { title: '新闻任务管理', icon: 'Setting' }
      },
      {
        path: '/kline-data',
        name: 'KlineData',
        component: () => import('@/views/kline-data/index.vue'),
        meta: { title: 'K 线数据管理', icon: 'DataLine' }
      },
      {
        path: '/kline-prediction',
        name: 'KlinePrediction',
        component: () => import('@/views/kline-prediction/index.vue'),
        meta: { title: 'K 线预测', icon: 'TrendCharts' }
      },
      {
        path: '/ai-stock-analysis',
        name: 'AIStockAnalysis',
        component: () => import('@/views/ai-stock-analysis/index.vue'),
        meta: { title: 'AI 股票分析', icon: 'ChatDotRound' }
      },
      {
        path: '/stock-recommend',
        name: 'StockRecommend',
        component: () => import('@/views/stock-recommend/index.vue'),
        meta: { title: '推荐选股', icon: 'StarFilled' }
      },
      {
        path: '/grid-screener',
        name: 'GridScreener',
        component: () => import('@/views/grid-screener/index.vue'),
        meta: { title: '网格选股', icon: 'Grid' }
      },
      {
        path: '/trading-agent-test',
        name: 'TradingAgentTest',
        component: () => import('@/views/trading-agent-test/index.vue'),
        meta: { title: 'Trading Agent', icon: 'MessageBox' }
      },
       {
        path: '/daily-reports',
        name: 'DailyReports',
        component: () => import('@/views/daily-reports/index.vue'),
        meta: { title: '日报管理', icon: 'Document' }
      },
      {
        path: '/debug',
        name: 'Debug',
        component: () => import('@/views/debug/index.vue'),
        meta: { title: 'LLM 调试', icon: 'Tools' }
      },
      {
        path: '/data-viewer',
        name: 'DataViewer',
        component: () => import('@/views/data-viewer/index.vue'),
        meta: { title: '数据查看', icon: 'DataLine' }
      },
      {
        path: '/logs',
        name: 'Logs',
        component: () => import('@/views/logs/index.vue'),
        meta: { title: '日志查看', icon: 'DocumentCopy' }
      },
      {
        path: '/settings',
        name: 'Settings',
        component: () => import('@/views/settings/index.vue'),
        meta: { title: '系统设置', icon: 'Setting' }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
