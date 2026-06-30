"""
推荐选股 API 路由
"""
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services.services.stock_recommend_service import get_stock_recommend_service
from src.monitor.logger import get_services_logger

logger = get_services_logger()

router = APIRouter(prefix="/stock-recommend", tags=["推荐选股"])


class RecommendRequest(BaseModel):
    industry: str = ""
    exclude_kechuangban: bool = False


@router.get("/industries")
async def get_industries():
    """获取行业列表"""
    try:
        from src.agents.tools.industry_tool import IndustryTool
        tool = IndustryTool()
        result = tool.get_list()
        industries = sorted([item["板块"] for item in result.get("data", []) if item.get("板块")])
        return {"code": 200, "data": industries}
    except Exception as e:
        logger.error(f"获取行业列表失败：{e}")
        return {"code": 500, "message": str(e), "data": []}


@router.post("/stream")
async def recommend_stream(request: RecommendRequest):
    """流式推荐选股"""
    service = get_stock_recommend_service()

    async def generate():
        try:
            async for event in service.recommend_stream(
                industry=request.industry.strip(),
                exclude_kechuangban=request.exclude_kechuangban,
            ):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error(f"推荐选股失败：{e}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
