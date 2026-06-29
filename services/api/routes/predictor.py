"""
股票预测 API 路由
调用 predictor_service 实现 K 线预测功能
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

# 调用 services 层
from services.services.predictor_service import PredictorService
from src.monitor.logger import services_logger

router = APIRouter(prefix="/predictor", tags=["股票预测"])


class PredictionRequest(BaseModel):
    """预测请求"""
    stock_code: str = Field(..., description="股票代码，如：600519")
    stock_name: Optional[str] = Field(None, description="股票名称")
    pred_len: int = Field(30, description="预测长度（K 线数量）", ge=1, le=100)
    lookback_days: int = Field(365, description="历史数据天数", ge=30, le=1000)
    temperature: float = Field(1.0, description="采样温度", ge=0.1, le=2.0)
    top_p: float = Field(0.9, description="Nucleus sampling 概率", ge=0.1, le=1.0)
    period: str = Field("daily", description="K 线周期：daily=日线，weekly=周线，monthly=月线", pattern="^(daily|weekly|monthly)$")
    sort_order: str = Field("desc", description="数据排序：desc=倒序（最新在前），asc=正序（最旧在前）", pattern="^(asc|desc)$")


class PredictionResponse(BaseModel):
    """预测响应"""
    success: bool
    stock_code: str
    stock_name: str
    predict_time: str
    model_name: str
    lookback: int
    pred_len: int
    historical_data: List[Dict[str, Any]]  # 历史 K 线
    prediction_data: List[Dict[str, Any]]  # 预测 K 线
    latest_prediction: Optional[Dict[str, Any]] = None  # 最新预测


@router.post("/predict", response_model=PredictionResponse)
async def predict_stock(request: PredictionRequest):
    """
    预测股票 K 线（调用 predictor_service）
    
    Args:
        request: 预测请求
        
    Returns:
        PredictionResponse: 预测结果
    """
    try:
        # 调用 services 层
        service = PredictorService()
        result = service.predict_stock(
            stock_code=request.stock_code,
            pred_len=request.pred_len,
            lookback_days=request.lookback_days,
            temperature=request.temperature,
            top_p=request.top_p,
            period=request.period,
            sort_order=request.sort_order
        )
        
        return PredictionResponse(
            success=True,
            stock_code=request.stock_code,
            stock_name=request.stock_name or request.stock_code,
            predict_time=result['predict_time'],
            model_name=result['model_name'],
            lookback=result['lookback'],
            pred_len=result['pred_len'],
            historical_data=result['historical_data'],
            prediction_data=result['prediction_data'],
            latest_prediction=result['latest_prediction']
        )
        
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        services_logger.error(f"预测失败：{e}")
        raise HTTPException(status_code=500, detail=f"预测失败：{str(e)}")


@router.get("/supported-models")
async def get_supported_models():
    """获取支持的预测模型列表"""
    return {
        'models': [
            {
                'name': 'Kronos-small',
                'description': '轻量级 K 线预测模型',
                'max_context': 2048,
                'default': True
            }
        ]
    }
