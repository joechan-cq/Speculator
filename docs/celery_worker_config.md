# Celery Worker 配置说明

## 📊 进程数量说明

### 默认配置（无 --concurrency 参数）
```
进程总数 = CPU 核心数 + 2
```

**示例（10 核 CPU）**：
- 1 个主进程
- 10 个 Worker Pool 进程（= CPU 核心数）
- 1-2 个 Consumer 进程
- **总计：约 12-13 个进程**

### 自定义并发数
```
进程总数 = --concurrency 值 + 2
```

**示例（--concurrency=4）**：
- 1 个主进程
- 4 个 Worker Pool 进程
- 1-2 个 Consumer 进程
- **总计：约 6-7 个进程**

---

## 🎯 推荐配置

### 开发环境
```bash
celery -A src.services.celery_config worker --loglevel=info --concurrency=4
```
- 节省内存和 CPU
- 足够的并发性能
- 约 6 个进程

### 生产环境
```bash
celery -A src.services.celery_config worker --loglevel=info
# 或
celery -A src.services.celery_config worker --loglevel=info --concurrency=$(sysctl -n hw.ncpu)
```
- 最大化性能
- 使用全部 CPU 核心
- 约 12 个进程（10 核 CPU）

### 测试/调试环境
```bash
celery -A src.services.celery_config worker --loglevel=info --concurrency=1 --pool=solo
```
- 单进程模式
- 便于调试
- 仅 1 个进程

---

## 📋 当前配置

您的项目当前配置（`scripts/start-all.sh`）：
```bash
celery -A src.services.celery_config worker --loglevel=info --concurrency=4
```

**进程数量**：约 6-7 个
- 1 个主进程
- 4 个 Worker Pool 进程
- 1-2 个 Consumer 进程

---

## 🔧 如何调整

编辑 `scripts/start-all.sh`，修改 `--concurrency` 参数：

```bash
# 增加并发（更高性能，更多资源占用）
celery -A src.services.celery_config worker --loglevel=info --concurrency=8

# 减少并发（更省资源）
celery -A src.services.celery_config worker --loglevel=info --concurrency=2
```

---

## 📈 监控 Worker 状态

### 查看进程
```bash
ps aux | grep celery
```

### 查看活跃任务
```bash
celery -A src.services.celery_config inspect active
```

### 查看注册任务
```bash
celery -A src.services.celery_config inspect registered
```

### 查看 Worker 状态
```bash
celery -A src.services.celery_config inspect stats
```

---

## ⚠️ 注意事项

1. **不是内存泄漏**：多个进程是 Celery 的正常架构
2. **停止服务**：使用 `scripts/stop-all.sh` 会停止所有子进程
3. **资源监控**：使用 `top` 或 `htop` 监控资源使用
4. **生产调优**：根据实际负载调整并发数

---

## 📚 参考资料

- [Celery Worker 官方文档](https://docs.celeryq.dev/en/stable/userguide/workers.html)
- [Celery 并发配置](https://docs.celeryq.dev/en/stable/userguide/workers.html#concurrency)
