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
    
    # 停止前端服务
    if [[ -n $FRONTEND_PID ]]; then
        echo "⏹️  停止前端服务 (PID: $FRONTEND_PID)..."
        kill $FRONTEND_PID 2>/dev/null
        wait $FRONTEND_PID 2>/dev/null
    fi
    
    # 停止 API 服务
    if [[ -n $API_PID ]]; then
        echo "⏹️  停止 API 服务 (PID: $API_PID)..."
        kill $API_PID 2>/dev/null
        wait $API_PID 2>/dev/null
    fi
    
    # 停止 Celery Worker
    if [[ -n $WORKER_PID ]]; then
        echo "⏹️  停止 Celery Worker (PID: $WORKER_PID)..."
        kill $WORKER_PID 2>/dev/null
        wait $WORKER_PID 2>/dev/null
    fi
    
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
celery -A services.celery_config worker --loglevel=info --concurrency=4 -Q collector,sentiment,predictor &
WORKER_PID=$!
echo "✅ Worker 已启动 (PID: $WORKER_PID, 并发数：4, 队列：collector,sentiment,predictor)"
echo ""

# 等待 2 秒
sleep 2

# 启动 FastAPI
echo "🌐 启动 FastAPI 服务..."
python -m uvicorn services.api.app:app --reload --host 0.0.0.0 --port 8188 &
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
echo "  按 Ctrl+C 一键停止所有服务"
echo "  或手动执行：kill $WORKER_PID $API_PID $FRONTEND_PID"
echo ""
echo "=============================="

# 等待用户中断（会被 trap 捕获）
wait
