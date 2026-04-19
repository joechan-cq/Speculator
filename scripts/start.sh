#!/bin/bash

echo "🚀 Speculator 系统启动脚本"
echo "=========================="
echo ""

# 检查 Redis 是否运行
echo "📊 检查 Redis 服务..."
if ! redis-cli ping > /dev/null 2>&1; then
    echo "❌ Redis 未运行，请先启动 Redis:"
    echo "   macOS: brew services start redis"
    echo "   Linux: sudo systemctl start redis"
    exit 1
fi
echo "✅ Redis 运行正常"
echo ""

# 启动 Celery Worker
echo "👷 启动 Celery Worker..."
celery -A src.services.celery_config worker --loglevel=info &
WORKER_PID=$!
echo "✅ Worker 已启动 (PID: $WORKER_PID)"
echo ""

# 等待 2 秒
sleep 2

# 启动 FastAPI
echo "🌐 启动 FastAPI 服务..."
python -m uvicorn src.services.api.app:app --reload --host 0.0.0.0 --port 8000 &
API_PID=$!
echo "✅ API 服务已启动 (PID: $API_PID)"
echo ""

echo "=========================="
echo "✨ 所有服务已启动!"
echo ""
echo "访问地址:"
echo "  - API 文档：http://localhost:8000/docs"
echo "  - 前端页面：http://localhost:3000 (需单独启动)"
echo ""
echo "停止服务:"
echo "  kill $WORKER_PID $API_PID"
echo ""

# 等待用户中断
wait
