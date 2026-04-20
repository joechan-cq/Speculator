#!/bin/bash

echo "🚀 Speculator 系统一键启动脚本"
echo "=============================="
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
python -m uvicorn src.services.api.app:app --reload --host 0.0.0.0 --port 8188 &
API_PID=$!
echo "✅ API 服务已启动 (PID: $API_PID)"
echo ""

# 启动前端
echo "🎨 启动前端开发服务器..."
if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
    cd frontend
    npm run dev &
    FRONTEND_PID=$!
    echo "✅ 前端服务已启动 (PID: $FRONTEND_PID)"
    cd ..
else
    echo "⚠️  前端目录不存在或未初始化"
    echo "   请先运行：cd frontend && npm install"
fi
echo ""

echo "=============================="
echo "✨ 所有服务已启动!"
echo ""
echo "访问地址:"
echo "  - 📖 API 文档：http://localhost:8188/docs"
echo "  - 🎨 前端页面：http://localhost:3088"
echo "  - 📊 Flower 监控：http://localhost:5556 (需单独安装 flower)"
echo ""
echo "停止服务:"
if [[ -n $FRONTEND_PID ]]; then
    echo "  kill $WORKER_PID $API_PID $FRONTEND_PID"
else
    echo "  kill $WORKER_PID $API_PID"
fi
echo ""
echo "按 Ctrl+C 停止所有服务"
echo "=============================="

# 等待用户中断
wait
