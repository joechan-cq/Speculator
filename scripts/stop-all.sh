#!/bin/bash

echo "🛑 Speculator 系统停止脚本"
echo "=============================="
echo ""

# 是否显示详细进程信息
VERBOSE=false
if [[ "$1" == "-v" || "$1" == "--verbose" ]]; then
    VERBOSE=true
fi

# 查找进程
echo "🔍 查找进程..."

# 查找 Celery Worker
WORKER_PID=$(pgrep -f "celery.*worker" | head -1)  # 只取主进程 PID
if [[ -n $WORKER_PID ]]; then
    # 获取所有 Celery 相关进程
    ALL_CELERY_PIDS=$(pgrep -f "celery")
    PID_COUNT=$(echo "$ALL_CELERY_PIDS" | wc -l | tr -d ' ')
    echo "✅ Celery Worker: 主进程 PID $WORKER_PID (共 $PID_COUNT 个子进程)"
    if [[ $VERBOSE == true ]]; then
        echo "   子进程：$(echo $ALL_CELERY_PIDS | tr '\n' ' ')"
    fi
else
    echo "⚠️  Celery Worker: 未运行"
fi

# 查找 FastAPI/Uvicorn
API_PID=$(pgrep -f "uvicorn.*src.services.api.app" | head -1)  # 只取主进程 PID
if [[ -n $API_PID ]]; then
    # 获取所有 Uvicorn 相关进程
    ALL_API_PIDS=$(pgrep -f "uvicorn")
    API_COUNT=$(echo "$ALL_API_PIDS" | wc -l | tr -d ' ')
    echo "✅ FastAPI: 主进程 PID $API_PID (共 $API_COUNT 个子进程)"
    if [[ $VERBOSE == true ]]; then
        echo "   子进程：$(echo $ALL_API_PIDS | tr '\n' ' ')"
    fi
else
    echo "⚠️  FastAPI: 未运行"
fi

# 查找 Vite/前端
FRONTEND_PID=$(pgrep -f "vite|npm run dev")
if [[ -n $FRONTEND_PID ]]; then
    echo "✅ 前端服务：PID $FRONTEND_PID"
else
    echo "⚠️  前端服务：未运行"
fi

echo ""
echo "=============================="
echo "确认停止所有服务？(y/N)"
read -r CONFIRM

if [[ $CONFIRM =~ ^[Yy]$ ]]; then
    echo ""
    echo "🛑 正在停止服务..."
    
    # 停止前端
    if [[ -n $FRONTEND_PID ]]; then
        echo "⏹️  停止前端服务..."
        kill $FRONTEND_PID 2>/dev/null
    fi
    
    # 停止 API
    if [[ -n $API_PID ]]; then
        echo "⏹️  停止 API 服务..."
        kill $API_PID 2>/dev/null
    fi
    
    # 停止 Worker
    if [[ -n $WORKER_PID ]]; then
        echo "⏹️  停止 Celery Worker..."
        kill $WORKER_PID 2>/dev/null
    fi
    
    # 等待进程退出
    sleep 2
    
    # 检查是否还有残留进程
    if pgrep -f "vite|npm run dev" > /dev/null 2>&1; then
        echo "⚠️  前端服务未完全停止，强制终止..."
        pkill -9 -f "vite|npm run dev"
    fi
    
    if pgrep -f "uvicorn.*src.services.api.app" > /dev/null 2>&1; then
        echo "⚠️  API 服务未完全停止，强制终止..."
        pkill -9 -f "uvicorn.*src.services.api.app"
    fi
    
    if pgrep -f "celery.*worker" > /dev/null 2>&1; then
        echo "⚠️  Celery Worker 未完全停止，强制终止..."
        pkill -9 -f "celery.*worker"
    fi
    
    echo ""
    echo "✅ 所有服务已停止"
else
    echo "❌ 已取消"
fi

echo ""
echo "👋 再见！"
