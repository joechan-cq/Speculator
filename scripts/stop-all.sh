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
API_PID=$(pgrep -f "uvicorn.*services.api.app" | head -1)  # 只取主进程 PID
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
    
    # 1. 先停止前端服务（最快）
    if [[ -n $FRONTEND_PID ]]; then
        echo "⏹️  停止前端服务..."
        kill -TERM $FRONTEND_PID 2>/dev/null
        sleep 1
        kill -9 $FRONTEND_PID 2>/dev/null
    fi
    
    # 2. 停止 API 服务（快速）
    if [[ -n $API_PID ]]; then
        echo "⏹️  停止 API 服务..."
        kill -TERM $API_PID 2>/dev/null
        
        # 等待最多 5 秒
        for i in {1..5}; do
            if ! kill -0 $API_PID 2>/dev/null; then
                break
            fi
            sleep 1
        done
        
        # 如果还在运行，强制杀死
        if kill -0 $API_PID 2>/dev/null; then
            echo "⚠️  API 未响应，强制停止..."
            kill -9 $API_PID 2>/dev/null
        fi
    fi
    
    # 3. 停止 Worker（必须先等进程退出，再清 broker 队列）
    # task_acks_late=True 会在进程退出时把 in-flight 消息放回队列；
    # 如果先 del 再 kill，re-queue 发生在 del 之后，消息仍会残留。
    if [[ -n $WORKER_PID ]]; then
        echo "⏹️  停止 Celery Worker..."
        kill -TERM $WORKER_PID 2>/dev/null

        for i in {1..8}; do
            kill -0 $WORKER_PID 2>/dev/null || break
            sleep 1
        done

        if kill -0 $WORKER_PID 2>/dev/null; then
            echo "⚠️  Worker 未响应，强制停止..."
            kill -9 $WORKER_PID 2>/dev/null
            sleep 1
        fi

        # Worker 完全退出后再清队列（含 re-queued in-flight 消息）
        REDIS_PORT=$(python3 -c "from config import get_config; print(get_config().ports.redis)" 2>/dev/null || echo 6379)
        redis-cli -p "$REDIS_PORT" del collector sentiment predictor > /dev/null 2>&1 && \
            echo "   已清空 broker 队列" || true
    fi
    
    # 4. 清理残留进程（包括 uvicorn --reload 的子进程、Celery 的 multiprocessing 子进程）
    echo "🧹 清理残留进程..."
    pkill -9 -f "uvicorn.*services.api.app" 2>/dev/null
    pkill -9 -f "vite.*frontend" 2>/dev/null
    pkill -9 -f "celery.*worker" 2>/dev/null
    # Celery 用 multiprocessing.spawn 衍生子进程，命令行不含 "celery"，需单独清理
    [[ -n $WORKER_PID ]] && pkill -9 -P "$WORKER_PID" 2>/dev/null || true
    # 清理所有仍占用 8188 端口的进程（uvicorn reload worker 会继承端口）
    STALE=$(lsof -ti :8188 2>/dev/null)
    [[ -n $STALE ]] && kill -9 $STALE 2>/dev/null || true
    
    echo ""
    echo "✅ 所有服务已停止"
else
    echo "❌ 已取消"
fi

echo ""
echo "👋 再见！"
