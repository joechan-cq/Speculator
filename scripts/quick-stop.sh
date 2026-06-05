#!/bin/bash

echo "⚡ Speculator 系统快速停止脚本"
echo "=============================="
echo ""

# 不询问确认，直接强制停止所有服务

echo "🛑 正在快速停止服务..."

# 1. 停止前端
FRONTEND_PID=$(pgrep -f "vite|npm run dev" | head -1)
if [[ -n $FRONTEND_PID ]]; then
    echo "⏹️  停止前端服务 (PID: $FRONTEND_PID)..."
    kill -9 $FRONTEND_PID 2>/dev/null
fi

# 2. 停止 API
API_PID=$(pgrep -f "uvicorn.*services.api.app" | head -1)
if [[ -n $API_PID ]]; then
    echo "⏹️  停止 API 服务 (PID: $API_PID)..."
    kill -9 $API_PID 2>/dev/null
fi

# 3. 停止 Celery Worker
WORKER_PID=$(pgrep -f "celery.*worker" | head -1)
if [[ -n $WORKER_PID ]]; then
    echo "⏹️  停止 Celery Worker (PID: $WORKER_PID)..."
    kill -9 $WORKER_PID 2>/dev/null
fi

# 4. 清理所有残留进程（含 Celery multiprocessing 子进程）
echo "🧹 清理残留进程..."
pkill -9 -f "uvicorn.*services.api.app" 2>/dev/null
pkill -9 -f "vite.*frontend" 2>/dev/null
[[ -n $WORKER_PID ]] && pkill -9 -P "$WORKER_PID" 2>/dev/null || true
pkill -9 -f "celery.*worker" 2>/dev/null

# 5. 清理端口
echo "🔌 释放端口..."
lsof -ti:8188 | xargs kill -9 2>/dev/null
lsof -ti:3088 | xargs kill -9 2>/dev/null

echo ""
echo "✅ 所有服务已强制停止"
echo "👋 再见！"
