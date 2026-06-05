# 开发指南

## 目录结构

```
frontend/
├── src/
│   ├── views/           # 页面组件（每个路由对应一个目录）
│   ├── components/ui/   # 基础 UI 组件（Button、Card、Badge 等）
│   ├── layout/          # 全局布局（侧边栏、顶部栏）
│   ├── api/             # API 调用函数（按模块分文件）
│   ├── stores/          # Pinia 状态（collector、websocket 等）
│   ├── services/        # WebSocket 服务
│   ├── router/          # Vue Router 路由定义
│   ├── utils/           # axios 封装、工具函数
│   └── assets/css/      # 全局样式（Tailwind 配置）
├── .env.example         # 环境变量示例
├── vite.config.js       # Vite 配置（含 API 代理）
└── package.json
```

---

## 前端开发

### 启动开发服务器

```bash
cd frontend
npm run dev
```

默认端口 3088，HMR 热更新。

### 环境变量

```bash
cp frontend/.env.example frontend/.env
```

| 变量 | 默认值 | 说明 |
|------|------|------|
| `VITE_APP_PORT` | `3088` | 前端端口 |
| `VITE_API_BASE_URL` | `http://localhost:8188` | API 地址 |
| `VITE_WS_BASE_URL` | `ws://localhost:8188` | WebSocket 地址 |

### UI 组件

项目使用基于 Radix Vue + Tailwind CSS v4 的自建组件库，位于 `frontend/src/components/ui/`：

| 组件 | 说明 |
|------|------|
| `Button` | 按钮，`variant`: default/outline/ghost/destructive/success/secondary |
| `Card` | 卡片容器，带圆角和边框 |
| `Badge` | 状态标签，`variant`: default/success/warning/destructive/outline |
| `Input` / `Textarea` | 输入框 |
| `Select` | 下拉选择 |
| `Switch` | 开关 |
| `Progress` | 进度条，`color`: default/success/warning/destructive |
| `Dialog` | 模态框 |
| `Tabs` | 选项卡 |
| `Toast` | 消息提示（通过 `useToast()` hook 调用） |
| `Table` | 数据表格 |
| `Slider` | 滑块 |

### 颜色体系

使用 CSS 变量 + `@theme` 配置，`globals.css` 定义了 `:root`（浅色）和 `.dark`（深色）两套变量。

主题色：`--primary: 243 75% 59%`（靛蓝）

支持深色/浅色切换，主题偏好持久化到 `localStorage`，默认深色。

### 添加新页面

1. 在 `frontend/src/views/` 下创建目录和 `index.vue`
2. 在 `frontend/src/router/index.js` 注册路由
3. 在 `frontend/src/layout/index.vue` 的 `iconMap` 中添加图标映射

### API 调用规范

使用 `src/utils/request.js` 封装的 axios 实例，自动处理 `VITE_API_BASE_URL` 前缀：

```js
import request from '@/utils/request'

const data = await request({ url: '/api/tasks/list', method: 'get' })
const result = await request({ url: '/api/collector/start', method: 'post', data: { ... } })
```

---

## 后端开发

### 项目根运行

所有 Python 命令在项目根目录运行（`Speculator/`）。

### 添加新 API 路由

在 `services/api/routes/` 下创建路由文件，在 `services/api/app.py` 中注册：

```python
from .routes.my_module import router as my_router
app.include_router(my_router, prefix="/api/my-module")
```

### 添加 Celery 任务

在 `src/tasks/` 下定义任务，使用 `@celery_app.task` 装饰：

```python
from services.celery_config import celery_app

@celery_app.task(bind=True, task_acks_late=True)
def my_task(self, param):
    ...
```

在 `src/tasks/__init__.py` 和 `src/tasks/registry.py` 中注册。

### 添加 Agent 工具

继承 `BaseTool`，在 `tools` 列表中声明工具元数据：

```python
from src.agents.base_tool import BaseTool

class MyTool(BaseTool):
    tools = [
        ("tool_name", "工具描述", "method_name", "参数描述", "返回值描述"),
    ]

    def method_name(self, param: str) -> dict:
        ...
```

在 `BaseAnalystAgent.__init__()` 中通过 `self.add_tool(MyTool())` 注册。

### 日志使用

```python
from src.monitor.logger import get_logger

logger = get_logger("my_module")
logger.info("...")
logger.error("...", exc_info=True)
```

日志文件按模块分目录存储在 `logs/` 下，每天轮转，保留 30 天。

---

## Tailwind CSS v4 注意事项

Tailwind v4 使用 `@layer` 机制，所有工具类在 `@layer utilities` 中。

**关键规则**：全局样式（`globals.css` 和组件 `<style>` 块中）的裸 CSS 选择器（如 `* { margin: 0 }`）优先级高于所有 Tailwind 工具类，会覆盖 `p-6`、`m-4` 等间距类。

需要设置全局基础样式时，放入 `@layer base`：

```css
@layer base {
  * {
    border-color: hsl(var(--border));
  }
}
```

---

## 前端页面一览

| 路由 | 页面 | 说明 |
|------|------|------|
| `/monitor` | 系统状态监控 | 服务状态、资源使用、任务队列 |
| `/collector` | 新闻任务管理 | 采集任务 CRUD、启停控制 |
| `/kline-prediction` | K 线预测 | 股票价格趋势预测 |
| `/ai-stock-analysis` | AI 股票分析 | 智能体深度分析报告 |
| `/trading-agent-test` | Trading Agent 测试 | 自动化交易控制台 |
| `/daily-reports` | 日报管理 | 查看和生成市场日报 |
| `/debug` | LLM 调试 | LLM 工具调用测试台 |
| `/data-viewer` | 数据查看 | 新闻/决策数据浏览 |
| `/logs` | 日志查看 | 实时日志流 |
| `/settings` | 系统设置 | LLM 配置、MCP 管理 |
