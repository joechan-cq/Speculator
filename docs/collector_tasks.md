# 📋 采集任务配置管理功能说明

## 🎯 功能概述

实现了完整的采集任务配置管理系统，支持从前端创建、配置、执行和管理三种类型的新闻采集任务：

1. **个股新闻采集** - 采集特定股票的新闻
2. **板块新闻采集** - 采集特定板块的新闻
3. **市场新闻采集** - 采集整体市场新闻

## 📁 文件结构

### 后端文件

```
src/
├── collector/
│   ├── models.py                    # 任务配置数据模型
│   ├── collect_task_config_service.py       # 任务配置管理服务
│   └── collect_task_scheduler.py            # Celery 任务调度器
└── services/
    └── api/
        └── routes/
            └── collector_tasks.py   # API 路由
```

### 前端文件

```
frontend/
└── src/
    └── views/
        └── collector-tasks/
            └── index.vue            # 任务管理页面
```

## 🚀 使用方法

### 1. 访问任务管理页面

启动系统后，访问：
```
http://localhost:3088/tasks
```

或从侧边栏菜单点击 **"任务配置"**

### 2. 创建任务

#### 创建个股新闻采集任务

1. 点击 **"新建任务"** 按钮
2. 填写表单：
   - **任务名称**: 如"茅台新闻采集"
   - **任务类型**: 选择"个股新闻"
   - **任务描述**: 可选
   - **股票代码**: 如 `600519`
   - **采集间隔**: 如 `3600` 秒（1 小时）
   - **重试次数**: `3` 次
   - **重试间隔**: `60` 秒
3. 点击 **"创建"**

#### 创建板块新闻采集任务

1. 点击 **"新建任务"** 按钮
2. 填写表单：
   - **任务名称**: 如"半导体板块新闻"
   - **任务类型**: 选择"板块新闻"
   - **板块名称**: 如 `半导体`
   - 其他参数同上

#### 创建市场新闻采集任务

1. 点击 **"新建任务"** 按钮
2. 填写表单：
   - **任务名称**: 如"市场新闻采集"
   - **任务类型**: 选择"市场新闻"
   - 其他参数同上
   - **注意**: 市场新闻不需要填写目标代码/名称

### 3. 管理任务

#### 执行任务
- 点击 **"执行"** 按钮，立即触发一次采集
- 任务会在后台异步执行
- 执行结果会更新到统计信息

#### 编辑任务
- 点击 **"编辑"** 按钮
- 修改参数（任务类型不可修改）
- 点击 **"保存"**

#### 启用/禁用任务
- 点击 **"启用"** 或 **"禁用"** 按钮
- 禁用的任务不会自动执行
- 禁用的任务无法直接执行

#### 删除任务
- 点击 **"删除"** 按钮
- 确认后任务会被永久删除

## 📊 统计信息

页面顶部显示统计摘要：

- **总任务数**: 创建的任务总数
- **运行中**: 当前正在执行的任务数
- **采集新闻数**: 累计采集的新闻数量
- **成功率**: 任务执行成功率

## 🔧 任务参数说明

### 采集间隔（秒）
- 任务自动执行的间隔时间
- 最小值：60 秒
- 建议设置：3600 秒（1 小时）或更长

### 重试次数
- 任务失败后的自动重试次数
- 范围：0-10
- 默认值：3

### 重试间隔（秒）
- 重试之间的等待时间
- 最小值：10 秒
- 默认值：60 秒

## 🎨 任务状态

### 启用状态
- ✅ **已启用**: 任务可以正常执行
- ⚪ **已禁用**: 任务被禁用，不会执行

### 运行状态
- 🟡 **运行中**: 任务正在执行
- ⚪ **未运行**: 任务未在运行

## 📝 API 接口

### 获取任务列表
```bash
GET /api/collector-tasks/list
```

### 获取单个任务
```bash
GET /api/collector-tasks/{task_id}
```

### 创建任务
```bash
POST /api/collector-tasks/create
{
  "name": "任务名称",
  "task_type": "stock|sector|market",
  "target_code": "股票代码（个股类型需要）",
  "target_name": "板块名称（板块类型需要）",
  "collection_interval": 3600,
  "retry_times": 3,
  "retry_interval": 60
}
```

### 更新任务
```bash
PUT /api/collector-tasks/{task_id}/update
```

### 删除任务
```bash
DELETE /api/collector-tasks/{task_id}/delete
```

### 执行任务
```bash
POST /api/collector-tasks/{task_id}/run
```

### 启用/禁用任务
```bash
POST /api/collector-tasks/{task_id}/enable
POST /api/collector-tasks/{task_id}/disable
```

### 获取统计摘要
```bash
GET /api/collector-tasks/stats/summary
```

## 🔄 自动执行

目前任务需要手动触发执行。如需实现定时自动执行，需要：

1. 启动 Celery Beat 服务
2. 配置定时任务调度器
3. 定期扫描到期的任务并执行

## ⚠️ 注意事项

1. **依赖 Redis**: 任务状态和调度依赖 Redis 服务
2. **Celery Worker**: 需要运行 Celery Worker 来执行任务
3. **数据库**: 任务配置存储在独立的 SQLite 数据库中
4. **权限**: 确保有数据库写入权限

## 🐛 故障排查

### 任务无法执行
- 检查 Celery Worker 是否运行
- 检查 Redis 服务是否正常
- 查看任务状态是否为"已启用"

### 统计数据不更新
- 检查数据库路径是否正确
- 查看日志确认任务是否真正执行
- 检查数据库写入权限

### 前端页面空白
- 检查 API 服务是否运行
- 查看浏览器控制台是否有错误
- 确认端口配置正确

## 🎉 示例

### 示例 1：创建茅台新闻采集任务

```json
{
  "name": "贵州茅台新闻采集",
  "task_type": "stock",
  "description": "每小时采集一次贵州茅台的新闻",
  "target_code": "600519",
  "target_name": "贵州茅台",
  "collection_interval": 3600,
  "retry_times": 3,
  "retry_interval": 60
}
```

### 示例 2：创建半导体板块采集任务

```json
{
  "name": "半导体板块新闻",
  "task_type": "sector",
  "description": "采集半导体行业相关新闻",
  "target_name": "半导体",
  "collection_interval": 7200,
  "retry_times": 2,
  "retry_interval": 120
}
```

### 示例 3：创建市场新闻采集任务

```json
{
  "name": "市场新闻采集",
  "task_type": "market",
  "description": "采集整体市场新闻",
  "collection_interval": 1800,
  "retry_times": 3,
  "retry_interval": 60
}
```

## 📚 相关文档

- [Celery 配置文档](../../src/services/README.md)
- [API 文档](http://localhost:8188/docs)
- [数据库模型](../../src/collector/models.py)
