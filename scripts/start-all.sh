#!/bin/bash

echo "🚀 Speculator 系统一键启动脚本"
echo "=============================="
echo ""

# 清理函数 - 停止所有服务
cleanup() {
    echo ""
    echo "=============================="
    echo "🛑 正在停止所有服务..."
    echo "=============================="
    
    # 1. 先停止前端服务（最快）
    if [[ -n $FRONTEND_PID ]]; then
        echo "⏹️  停止前端服务 (PID: $FRONTEND_PID)..."
        kill -TERM $FRONTEND_PID 2>/dev/null
        sleep 1
        kill -9 $FRONTEND_PID 2>/dev/null
        wait $FRONTEND_PID 2>/dev/null
    fi
    
    # 2. 停止 API 服务（发送 SIGTERM，等待 5 秒，不行就 SIGKILL）
    if [[ -n $API_PID ]]; then
        echo "⏹️  停止 API 服务 (PID: $API_PID)..."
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
            echo "⚠️  API 服务未响应 SIGTERM，强制停止..."
            kill -9 $API_PID 2>/dev/null
        fi
        wait $API_PID 2>/dev/null

        # --reload 会 spawn 子进程，通过进程组一起清理
        if [[ -n $API_PGID ]]; then
            kill -9 -- -$API_PGID 2>/dev/null || true
        fi
    fi
    
    # 3. 停止 Celery Worker（必须先等进程退出，再清 broker 队列）
    if [[ -n $WORKER_PID ]]; then
        echo "⏹️  停止 Celery Worker (PID: $WORKER_PID)..."
        kill -TERM $WORKER_PID 2>/dev/null

        for i in {1..8}; do
            kill -0 $WORKER_PID 2>/dev/null || break
            sleep 1
        done

        if kill -0 $WORKER_PID 2>/dev/null; then
            echo "⚠️  Worker 未响应 SIGTERM，强制停止..."
            kill -9 $WORKER_PID 2>/dev/null
            sleep 1
        fi
        wait $WORKER_PID 2>/dev/null

        # Worker 完全退出后再清队列（含 re-queued in-flight 消息）
        REDIS_PORT=$(python3 -c "from config import get_config; print(get_config().ports.redis)" 2>/dev/null || echo 6379)
        redis-cli -p "$REDIS_PORT" del collector sentiment predictor > /dev/null 2>&1 && \
            echo "   已清空 broker 队列" || true
    fi
    
    # 4. 清理可能残留的 uvicorn 子进程、Celery multiprocessing 子进程
    echo "🧹 清理残留进程..."
    [[ -n $WORKER_PID ]] && pkill -9 -P "$WORKER_PID" 2>/dev/null || true
    pkill -9 -f "uvicorn.*services.api.app" 2>/dev/null
    pkill -9 -f "vite.*frontend" 2>/dev/null
    # uvicorn --reload 的 worker 子进程通过 multiprocessing.spawn 启动，命令行不含 "uvicorn"，需通过端口清理
    STALE=$(lsof -ti :8188 2>/dev/null)
    [[ -n $STALE ]] && kill -9 $STALE 2>/dev/null || true
    
    echo ""
    echo "✅ 所有服务已停止"
    echo "👋 再见！"
    exit 0
}

# 捕获 Ctrl+C 信号
trap cleanup INT TERM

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
# 开发环境：使用 4 个并发进程（节省资源）
# 生产环境可改为：--concurrency=$(sysctl -n hw.ncpu) 或直接省略使用默认值
# 监听 collector、sentiment 和 predictor 队列
# 使用 --workdir 确保使用项目根目录，避免数据库路径问题
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

# 清空 Celery broker 队列中的历史积压消息，防止启动时批量重跑
echo "🧹 清空 Celery 历史积压队列..."
REDIS_PORT=$(python3 -c "from config import get_config; print(get_config().ports.redis)" 2>/dev/null || echo 6379)
redis-cli -p "$REDIS_PORT" del collector sentiment predictor > /dev/null 2>&1 && echo "✅ 队列已清空" || echo "⚠️  队列清空失败（Redis 未连接？）"
echo ""

celery -A services.celery_config worker --loglevel=info --concurrency=4 -Q collector,sentiment,predictor &
WORKER_PID=$!
echo "✅ Worker 已启动 (PID: $WORKER_PID, 并发数：4, 队列：collector,sentiment,predictor)"
echo ""

# 等待 2 秒
sleep 2

# 启动 FastAPI
echo "🌐 启动 FastAPI 服务..."
# 清理占用端口的残留进程
STALE_PID=$(lsof -ti :8188 2>/dev/null)
if [[ -n $STALE_PID ]]; then
    echo "⚠️  端口 8188 被残留进程占用 (PID: $STALE_PID)，正在清理..."
    kill -9 $STALE_PID 2>/dev/null
    sleep 1
fi
python -m uvicorn services.api.app:app --reload --host 0.0.0.0 --port 8188 &
API_PID=$!
API_PGID=$(ps -o pgid= -p $API_PID 2>/dev/null | tr -d ' ')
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
echo "  按 Ctrl+C 一键停止所有服务"
echo "  或手动执行：kill $WORKER_PID $API_PID $FRONTEND_PID"
echo ""
echo "=============================="

# 等待用户中断（会被 trap 捕获）
wait
