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
    
    # 停止 Worker（先撤销所有 Celery 任务，再优雅关闭）
    if [[ -n $WORKER_PID ]]; then
        echo "⏹️  停止 Celery Worker..."
        
        # 先撤销所有 pending 和 running 的 Celery 任务
        echo "   撤销所有待执行和运行中的任务..."
        python3 -c "
from services.celery_config import celery_app
import redis
import json

# 撤销所有 pending 任务
celery_app.control.purge()
print('   已清空 pending 任务队列')

# 清理 Redis 中的运行状态
redis_client = redis.Redis(host='localhost', port=6379, db=2, decode_responses=True)
for key in redis_client.keys('task:status:*'):
    data = redis_client.get(key)
    if data:
        status_info = json.loads(data)
        if status_info.get('status') == 'running':
            celery_task_id = status_info.get('celery_task_id')
            if celery_task_id:
                celery_app.control.revoke(celery_task_id, terminate=True, signal='TERM')
            status_info['status'] = 'failed'
            status_info['error'] = '系统停止，任务被中断'
            redis_client.setex(key, 3600, json.dumps(status_info, ensure_ascii=False))
print('   已清理 Redis 中的运行状态')
" 2>/dev/null || echo "   ⚠️  任务撤销失败（继续停止 Worker）"
        
        # 优雅关闭 Worker（等待当前任务完成，最多 30 秒）
        kill -TERM $WORKER_PID 2>/dev/null
        
        echo "   等待 Worker 优雅退出（最多 30 秒）..."
        for i in $(seq 1 30); do
            if ! pgrep -f "celery.*worker" > /dev/null 2>&1; then
                echo "   Worker 已退出"
                break
            fi
            sleep 1
        done
    fi
    
    # 等待进程退出
    sleep 1
    
    # 检查是否还有残留进程
    if pgrep -f "vite|npm run dev" > /dev/null 2>&1; then
        echo "⚠️  前端服务未完全停止，强制终止..."
        pkill -9 -f "vite|npm run dev"
    fi
    
    if pgrep -f "uvicorn.*services.api.app" > /dev/null 2>&1; then
        echo "⚠️  API 服务未完全停止，强制终止..."
        pkill -9 -f "uvicorn.*services.api.app"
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
