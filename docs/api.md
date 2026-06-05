# API 参考

Base URL：`http://localhost:8188`

完整交互式文档：`http://localhost:8188/docs`（Swagger UI）

---

## 系统状态

### GET /api/system/status
获取所有服务运行状态。

```json
{
  "services": {
    "redis":  { "status": "running", "port": 6379 },
    "api":    { "status": "running" },
    "celery": { "status": "running" }
  }
}
```

### POST /api/system/control
启动或重启服务。

请求参数：
- Query: `service` — `api` | `celery`
- Body: `{ "action": "start" | "restart" }`

---

## 系统配置

### GET /api/config
获取当前系统配置（LLM、市场数据等）。

### PUT /api/config
更新系统配置（热更新，无需重启）。

### GET /api/config/schema
获取配置的 JSON Schema（用于前端表单生成）。

---

## 新闻采集任务

### GET /api/collector/tasks
获取所有采集任务列表。

### POST /api/collector/tasks
创建新采集任务。

```json
{
  "task_type": "stock",
  "target_code": "600519",
  "target_name": "贵州茅台",
  "cron_expression": "0 9,12,15 * * 1-5"
}
```

`task_type`：`stock` | `sector` | `market`

### PUT /api/collector/tasks/{task_id}
更新任务配置。

### DELETE /api/collector/tasks/{task_id}
删除采集任务。

### POST /api/collector/tasks/{task_id}/trigger
立即触发一次采集（不等待定时调度）。

### POST /api/collector/start
启动采集调度服务。

### POST /api/collector/stop
停止采集调度服务。

### GET /api/collector/status
获取采集服务运行状态和统计信息。

---

## 情绪分析

### POST /api/sentiment/analyze
对指定新闻做情绪分析。

```json
{ "news_id": 123 }
```

### POST /api/sentiment/batch
批量触发情绪分析任务。

### GET /api/sentiment/status
获取情绪分析队列状态。

---

## 任务管理

### GET /api/tasks/list
获取所有 Celery 任务列表（含状态、下次执行时间）。

### GET /api/tasks/stats/summary
获取任务统计摘要。

```json
{
  "total_tasks": 12,
  "running_tasks": 2,
  "pending_tasks": 3,
  "success_rate": 95.5
}
```

---

## K 线预测

### POST /api/predictor/predict
对指定股票进行价格预测。

```json
{
  "symbol": "600519",
  "pred_len": 30,
  "context_len": 200
}
```

---

## AI 智能体

### POST /api/agent/analyze
触发 AI 股票分析。

```json
{
  "symbol": "600519",
  "question": "分析近期走势和投资价值"
}
```

### GET /api/agent/reports
获取历史分析报告列表。

### GET /api/agent/reports/{report_id}
获取指定报告详情。

---

## 日报

### POST /api/daily-report/generate
触发日报生成任务。

### GET /api/daily-report/list
获取历史日报列表。

### GET /api/daily-report/{date}
获取指定日期的日报（格式：`2026-06-05`）。

---

## 交易 Agent

### GET /api/trading/status
获取交易服务状态、设备连接状态、唤醒任务列表。

### POST /api/trading/start
启动交易服务。

### POST /api/trading/stop
停止交易服务。

### GET /api/trading/devices
获取已连接的 ADB 设备列表。

### POST /api/trading/device/connect
连接 Android 设备。

```json
{ "serial": "192.168.1.100:5555" }
```

### POST /api/trading/device/disconnect
断开设备连接。

### GET /api/trading/logs
获取交易日志列表。

### DELETE /api/trading/history
清除历史数据。

Query: `scope` — `logs` | `decisions` | `all`

---

## MCP

### GET /api/mcp/status
获取所有 MCP Server 运行状态。

```json
{
  "success": true,
  "enabled": true,
  "running": 1,
  "total": 2,
  "servers": [
    { "name": "duckduckgo", "running": true, "port": 8765, "pid": 1234 }
  ]
}
```

---

## 数据查看

### GET /api/data/news
查询新闻数据（支持分页和过滤）。

### GET /api/data/decisions
查询交易决策记录。

---

## WebSocket

### WS /ws
主 WebSocket 连接，接收实时事件推送。

消息格式：
```json
{
  "type": "event",
  "eventType": "task_updated",
  "data": { ... }
}
```

常见事件类型：

| eventType | 说明 |
|-----------|------|
| `task_updated` | 任务状态变更 |
| `task_status_changed` | 任务执行状态改变 |
| `collector_status` | 采集服务状态更新 |
| `system_status` | 系统服务状态变更 |
| `connected` | 连接建立确认 |

### WS /api/trading/logs/stream
Trading Agent 日志流，实时推送 Agent 运行日志。

消息格式：
```json
{
  "time": "2026-06-05T10:30:00",
  "type": "thinking",
  "message": "分析茅台近期走势..."
}
```

日志类型：`thinking` | `tool` | `decision` | `risk` | `system` | `error`

### WS /api/trading/video
Android 设备屏幕视频流，H.264 编码的二进制帧数据（需浏览器支持 WebCodecs，Chrome 94+）。
