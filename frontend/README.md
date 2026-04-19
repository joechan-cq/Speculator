# Frontend - 前端管理页面

基于 Vue 3 + Element Plus 的管理前端，提供可视化的系统管理界面。

## 📁 目录结构

```
frontend/
├── src/
│   ├── api/                    # API 接口
│   │   └── collector.js        # 新闻采集 API
│   ├── layout/                 # 布局组件
│   │   └── index.vue           # 主布局（侧边栏 + 顶栏 + 内容区）
│   ├── router/                 # 路由配置
│   │   └── index.js
│   ├── stores/                 # Pinia 状态管理
│   │   └── collector.js        # 新闻采集状态
│   ├── utils/                  # 工具函数
│   │   └── request.js          # Axios 封装
│   ├── views/                  # 页面组件
│   │   ├── collector/          # 新闻采集页面
│   │   ├── monitor/            # 系统监控页面
│   │   ├── logs/               # 日志查看页面
│   │   └── settings/           # 系统设置页面
│   ├── App.vue                 # 根组件
│   └── main.js                 # 入口文件
├── index.html
├── package.json
└── vite.config.js
```

## 🔧 安装

### 1. 安装 Node.js（v18+）

```bash
# macOS
brew install node

# 或使用 nvm
nvm install 18
```

### 2. 安装依赖

```bash
cd frontend
npm install
```

## 🚀 开发

### 启动开发服务器

```bash
npm run dev
```

访问：http://localhost:3000

开发服务器会自动代理 API 请求到后端（http://localhost:8000）

### 构建生产版本

```bash
npm run build
```

构建产物输出到 `dist/` 目录

### 预览生产构建

```bash
npm run preview
```

## 📄 页面说明

### 1. 新闻采集（/collector）

**功能**:
- ✅ 启动/停止新闻采集服务
- ✅ 配置监控股票列表
- ✅ 立即执行采集
- ✅ 查看服务运行状态
- ✅ 查看最近任务
- ✅ 配置采集参数

**实时功能**:
- WebSocket 实时状态更新
- 运行时长、采集次数统计
- 任务执行进度

### 2. 系统监控（/monitor）- 开发中

**计划功能**:
- CPU、内存使用率
- 磁盘空间
- 网络 IO
- 活跃任务数
- Celery Worker 状态

### 3. 日志查看（/logs）- 开发中

**计划功能**:
- 实时日志流
- 日志级别筛选
- 关键字搜索
- 日志下载

### 4. 系统设置（/settings）- 开发中

**计划功能**:
- 数据库配置
- 日志配置
- 定时任务配置
- 用户权限管理

## 🎨 UI 组件库

使用 [Element Plus](https://element-plus.org/) 组件库：

```vue
<template>
  <el-button type="primary">主要按钮</el-button>
  <el-card>卡片内容</el-card>
  <el-table :data="tableData">表格内容</el-table>
</template>
```

## 📡 API 调用

使用封装的 Axios 实例：

```javascript
// src/api/collector.js
import request from '@/utils/request'

export function getCollectorStatus() {
  return request({
    url: '/collector/status',
    method: 'get'
  })
}
```

在组件中使用：

```vue
<script setup>
import { getCollectorStatus } from '@/api/collector'

const status = await getCollectorStatus()
</script>
```

## 🔌 WebSocket 连接

使用 Pinia Store 管理 WebSocket 连接：

```javascript
// stores/collector.js
export const useCollectorStore = defineStore('collector', {
  actions: {
    connectWebSocket() {
      const wsUrl = `ws://${window.location.host}/ws/status`
      this.websocket = new WebSocket(wsUrl)
      
      this.websocket.onmessage = (event) => {
        const data = JSON.parse(event.data)
        // 处理状态更新
      }
    }
  }
})
```

## 🎯 添加新页面

### 1. 创建页面组件

```vue
<!-- src/views/mypage/index.vue -->
<template>
  <div class="my-page">
    <el-card>
      <template #header>我的页面</template>
      <!-- 页面内容 -->
    </el-card>
  </div>
</template>
```

### 2. 添加路由

```javascript
// src/router/index.js
{
  path: '/mypage',
  name: 'MyPage',
  component: () => import('@/views/mypage/index.vue'),
  meta: { title: '我的页面', icon: 'User' }
}
```

### 3. 侧边栏会自动显示新页面

无需额外配置，路由添加后侧边栏会自动渲染菜单项。

## 🎨 样式规范

使用 Scoped CSS：

```vue
<style scoped>
.my-page {
  padding: 20px;
}

.title {
  font-size: 18px;
  font-weight: bold;
}
</style>
```

## 📦 部署

### 1. 构建

```bash
npm run build
```

### 2. 部署到生产环境

将 `dist/` 目录部署到 Web 服务器（Nginx、Apache 等）

### 3. Nginx 配置示例

```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    root /path/to/frontend/dist;
    index index.html;
    
    location / {
        try_files $uri $uri/ /index.html;
    }
    
    location /api {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
    
    location /ws {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

## ⚠️ 注意事项

1. **开发环境需要后端服务运行** - 启动前端前确保 API 服务在 8000 端口运行
2. **跨域问题** - 开发环境使用 Vite 代理解决，生产环境需要配置 CORS
3. **WebSocket 连接** - 确保防火墙允许 WebSocket 连接

## 🐛 常见问题

### Q: 页面空白，控制台报错 404

**解决**: 检查路由配置，确保使用了正确的路由模式

### Q: API 请求失败

**解决**: 确保后端服务已启动，检查 `vite.config.js` 中的代理配置

### Q: WebSocket 连接失败

**解决**: 检查后端 WebSocket 服务是否正常运行，端口是否正确
