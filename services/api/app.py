"""
FastAPI 应用主入口
"""
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from services.api.routes.collector import router as collector_router
from services.api.routes.system import router as system_router
from services.api.routes.collector_tasks import router as collector_tasks_router
from services.api.routes.tasks import router as tasks_router
from services.api.routes.data_viewer import router as data_viewer_router
from services.api.routes.predictor import router as predictor_router
from services.api.routes.logs import router as logs_router
from services.api.routes.sentiment import router as sentiment_router
from services.api.routes.sentiment_tasks import router as sentiment_tasks_router
from services.api.routes.agent import router as agent_router
from services.api.routes.agent_logs import router as agent_logs_router
from services.api.routes.llm_debug import router as llm_debug_router
from services.api.routes.daily_reports import router as daily_reports_router
from services.api.routes.trading import router as trading_router
from services.api.routes.stock_recommend import router as stock_recommend_router
from services.api.routes.grid_screener import router as grid_screener_router
from services.api.routes.notification import router as notification_router
from services.api.routes.kline import router as kline_router
from services.api.routes.scheduler import router as scheduler_router
from services.api.routes.websocket import websocket_endpoint
from src.monitor.logger import services_logger
import asyncio

# 创建 FastAPI 应用
app = FastAPI(
    title="Speculator API",
    description="Speculator 量化交易平台 - 服务层 API",
    version="1.0.0"
)

# CORS 配置（允许前端访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(collector_router, prefix="/api")
app.include_router(system_router, prefix="/api")
app.include_router(collector_tasks_router, prefix="/api")
app.include_router(tasks_router, prefix="/api")
app.include_router(data_viewer_router, prefix="/api")
app.include_router(predictor_router, prefix="/api")
app.include_router(logs_router, prefix="/api")
app.include_router(sentiment_router, prefix="/api")
app.include_router(sentiment_tasks_router, prefix="/api")
app.include_router(agent_router, prefix="/api")
app.include_router(agent_logs_router, prefix="/api")
app.include_router(llm_debug_router, prefix="/api")
app.include_router(daily_reports_router, prefix="/api")
app.include_router(trading_router, prefix="/api")
app.include_router(stock_recommend_router, prefix="/api")
app.include_router(grid_screener_router, prefix="/api")
app.include_router(notification_router, prefix="/api")
app.include_router(kline_router, prefix="/api")
app.include_router(scheduler_router, prefix="/api")

# WebSocket 路由
app.websocket("/ws")(websocket_endpoint)


# 挂载静态文件目录（前端页面）
frontend_dir = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir / "static")), name="static")


# 前端页面路由
@app.get("/")
async def root():
    """返回前端首页"""
    index_file = frontend_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {
        "message": "Speculator API 服务已启动",
        "docs": "/docs",
        "frontend": "/ (前端页面，需构建)"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


# 启动事件
@app.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    services_logger.info("Speculator API 服务启动")
    
    # 初始化 Celery 配置（确保 API 服务使用正确的 Redis broker）
    from services.celery_config import celery_app
    services_logger.info("Celery 应用已初始化")

    # 向 TradingService 注入当前事件循环，供跨线程回调使用
    from services.services.trading_service import get_trading_service
    get_trading_service().set_event_loop(asyncio.get_event_loop())

    # 若已配置微信通知，启动后台接收循环（维持 context token）
    try:
        from config import get_config
        cfg = get_config()
        if cfg.notification.wechat.enabled and cfg.notification.wechat.admin_user_id:
            from src.notifier.wechat_bot import ensure_polling
            await ensure_polling()
            services_logger.info("微信通知接收循环已启动")
    except Exception as e:
        services_logger.warning(f"微信通知启动失败（不影响主服务）：{e}")

    # 自动启动 WakeupService，确保进程重启后仍能执行数据库中的待唤醒任务
    try:
        from services.services.trading_service import get_trading_service as _get_ts
        _ts = _get_ts()
        from src.agents.trading_agent.wakeup_service import wakeup_service
        wakeup_service.llm_client = _ts._create_trading_llm_client()
        wakeup_service.start()
        services_logger.info("WakeupService 已随应用启动")
    except Exception as e:
        services_logger.warning(f"WakeupService 自动启动失败（不影响其他功能）：{e}")
    
    # 使用 src 层的系统初始化模块
    from src.system_init import SystemInitializer
    
    # 初始化数据库和任务
    SystemInitializer.initialize_all()

    # 连接 MCP 客户端（后台启动，不阻塞服务器就绪）
    asyncio.create_task(SystemInitializer.init_mcp_clients())

    # 启动任务调度器
    from src.tasks.scheduler import scheduler
    await scheduler.start()

    
    # 注册 API 服务心跳
    from datetime import datetime
    from config import get_config
    from src.storage.redis_client import get_redis_client
    config = get_config()
    redis_client = get_redis_client(db=0)
    heartbeat_key = "system:heartbeat:api"
    redis_client.set(heartbeat_key, datetime.now().isoformat(), ex=30)
    services_logger.info("API 服务心跳已注册")
    
    # 启动定期心跳任务
    asyncio.create_task(heartbeat_task())


async def heartbeat_task():
    """定期更新 API 服务心跳"""
    from datetime import datetime
    from config import get_config
    from src.storage.redis_client import get_redis_client
    config = get_config()
    redis_client = get_redis_client(db=0)
    heartbeat_key = "system:heartbeat:api"
    
    while True:
        await asyncio.sleep(10)  # 每 10 秒更新一次心跳
        try:
            redis_client.set(heartbeat_key, datetime.now().isoformat(), ex=30)
        except Exception as e:
            services_logger.error(f"心跳更新失败：{e}")


# 关闭事件
@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    services_logger.info("Speculator API 服务关闭")

    # 停止 WakeupService
    try:
        from src.agents.trading_agent.wakeup_service import wakeup_service
        await wakeup_service.stop()
    except Exception:
        pass

    # 关闭 WeChat bot 连接，防止重启后新旧连接并存导致重复消息
    try:
        from src.notifier.wechat_bot import shutdown as wechat_shutdown
        await wechat_shutdown()
    except Exception:
        pass

    # 断开 scrcpy 设备连接（在线程池中运行，避免 join 阻塞 event loop）
    try:
        from services.services.trading_service import get_trading_service
        await asyncio.to_thread(get_trading_service().disconnect_device)
    except Exception:
        pass

    # 停止任务调度器
    from src.tasks.scheduler import scheduler
    await scheduler.stop()

    # 清理 MCP Server 资源
    from src.system_init import SystemInitializer
    SystemInitializer.cleanup_mcp_servers()

    # 清理 Celery worker 的 multiprocessing 子进程（spawn_main）
    # Celery 用 multiprocessing.spawn 衍生子进程，其命令行不含 "celery"，
    # SIGTERM 到主 worker 时子进程可能成为孤儿。
    import subprocess, signal
    try:
        result = subprocess.run(
            ["pgrep", "-f", "from multiprocessing.spawn import spawn_main"],
            capture_output=True, text=True
        )
        for pid_str in result.stdout.strip().splitlines():
            try:
                import os
                os.kill(int(pid_str), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass
    except Exception:
        pass


def main():
    """主函数，用于直接运行"""
    import uvicorn
    from config import get_config
    
    config = get_config()
    port = config.ports.api
    
    uvicorn.run(
        "services.api.app:app",
        host="0.0.0.0",
        port=port,
        reload=True
    )


if __name__ == "__main__":
    main()
