"""
FastAPI 应用主入口
"""
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from src.services.api.routes.collector import router as collector_router
from src.services.api.websocket import websocket_endpoint, redis_pubsub_listener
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

# WebSocket 路由
app.websocket("/ws/status")(websocket_endpoint)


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
    print("🚀 Speculator API 服务启动")
    
    # 启动 Redis 发布订阅监听器
    asyncio.create_task(redis_pubsub_listener())


# 关闭事件
@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    print("🛑 Speculator API 服务关闭")


def main():
    """主函数，用于直接运行"""
    import uvicorn
    
    uvicorn.run(
        "src.services.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )


if __name__ == "__main__":
    main()
