"""
股票预测 API 路由
"""
from fastapi import APIRouter, HTTPException, Body
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import pandas as pd
from datetime import datetime, timedelta
import akshare as ak
import numpy as np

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
    预测股票 K 线
    
    Args:
        request: 预测请求
        
    Returns:
        PredictionResponse: 预测结果
    """
    try:
        # 1. 获取历史 K 线数据
        period_map = {
            'daily': '日线',
            'weekly': '周线',
            'monthly': '月线'
        }
        print(f"📊 正在获取 {request.stock_code} 的{period_map.get(request.period, '日线')}数据...")
        df = get_stock_kline(request.stock_code, request.lookback_days, request.period)
        
        if df.empty:
            print(f"❌ 无法获取股票 {request.stock_code} 的 K 线数据，请检查网络连接或股票代码是否正确")
            raise HTTPException(
                status_code=500, 
                detail=f"无法获取股票 {request.stock_code} 的 K 线数据，请检查：\n1. 网络连接是否正常\n2. 股票代码是否正确\n3. 股市是否休市"
            )
        
        print(f"✅ 获取到 {len(df)} 条历史数据")
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 获取 K 线数据失败：{e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"获取股票数据失败：{str(e)}\n请检查网络连接或稍后重试"
        )
        
        # 2. 执行预测（使用 Kronos 模型）
        print(f"🔮 正在使用 Kronos 模型预测，预测长度：{request.pred_len}...")
        prediction_df = generate_kronos_prediction(
            df, 
            request.pred_len, 
            request.period,
            request.temperature,
            request.top_p
        )
        print(f"✅ 预测完成，生成 {len(prediction_df)} 条预测数据")
        
        # 3. 准备响应数据
        historical_data = prepare_historical_data(df)
        prediction_data = prepare_prediction_data(prediction_df)
        latest_pred = prediction_df.iloc[-1].to_dict() if not prediction_df.empty else None
        
        return PredictionResponse(
            success=True,
            stock_code=request.stock_code,
            stock_name=request.stock_name or request.stock_code,
            predict_time=datetime.now().isoformat(),
            model_name="Kronos-small",
            lookback=len(df),
            pred_len=request.pred_len,
            historical_data=historical_data,
            prediction_data=prediction_data,
            latest_prediction=latest_pred
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 预测失败：{e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"预测失败：{str(e)}")


def get_stock_kline(stock_code: str, days: int = 365, period: str = "daily") -> pd.DataFrame:
    """
    获取股票 K 线数据
    
    Args:
        stock_code: 股票代码
        days: 获取天数
        period: K 线周期 (daily/weekly/monthly)
        
    Returns:
        pd.DataFrame: K 线数据
    """
    try:
        # 使用 AKShare 获取 K 线数据
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period=period,
            start_date=(datetime.now() - timedelta(days=days)).strftime("%Y%m%d"),
            end_date=datetime.now().strftime("%Y%m%d"),
            adjust="qfq"  # 前复权
        )
        
        if df.empty:
            return pd.DataFrame()
        
        # 重命名列
        df = df.rename(columns={
            '日期': 'date',
            '开盘': 'open',
            '最高': 'high',
            '最低': 'low',
            '收盘': 'close',
            '成交量': 'volume',
            '成交额': 'amount'
        })
        
        # 设置索引
        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)
        
        # 选择需要的列
        required_cols = ['open', 'high', 'low', 'close']
        optional_cols = ['volume', 'amount']
        
        available_cols = [col for col in required_cols + optional_cols if col in df.columns]
        df = df[available_cols]
        
        return df
        
    except Exception as e:
        print(f"获取 K 线数据失败：{e}")
        return pd.DataFrame()


def generate_kronos_prediction(
    historical_df: pd.DataFrame, 
    pred_len: int, 
    period: str = "daily",
    temperature: float = 1.0,
    top_p: float = 0.9
) -> pd.DataFrame:
    """
    使用 Kronos 模型生成真实预测
    
    Args:
        historical_df: 历史 K 线数据
        pred_len: 预测长度
        period: K 线周期 (daily/weekly/monthly)
        temperature: 采样温度
        top_p: Top P 参数
        
    Returns:
        pd.DataFrame: 预测数据
    """
    try:
        from src.predictor.kronos_predictor import KlinePredictor
        
        # 使用本地缓存的 Kronos-small 模型
        model_path = "/Users/joechan/.cache/huggingface/hub/models--NeoQuasar--Kronos-small/snapshots/901c26c1332695a2a8f243eb2f37243a37bea320"
        
        # 创建预测器
        predictor = KlinePredictor(model_name=model_path)
        
        # 执行预测
        result = predictor.predict(
            df=historical_df,
            pred_len=pred_len,
            temperature=temperature,
            top_p=top_p,
            sample_count=1
        )
        
        # 转换为 DataFrame
        pred_df = result.df.copy()
        pred_df['is_prediction'] = True
        
        return pred_df
        
    except ImportError as e:
        print(f"⚠️  Kronos 模型导入失败：{e}")
        raise
    except Exception as e:
        print(f"⚠️  Kronos 预测失败：{e}")
        raise


def prepare_historical_data(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """准备历史数据（转换为前端格式）"""
    result = []
    for date, row in df.iterrows():
        result.append({
            'date': date.strftime('%Y-%m-%d'),
            'open': round(row['open'], 2),
            'high': round(row['high'], 2),
            'low': round(row['low'], 2),
            'close': round(row['close'], 2),
            'volume': int(row.get('volume', 0)),
            'is_prediction': False
        })
    return result


def prepare_prediction_data(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """准备预测数据（转换为前端格式）"""
    result = []
    for date, row in df.iterrows():
        result.append({
            'date': date.strftime('%Y-%m-%d'),
            'open': round(row['open'], 2),
            'high': round(row['high'], 2),
            'low': round(row['low'], 2),
            'close': round(row['close'], 2),
            'volume': int(row.get('volume', 0)),
            'is_prediction': True
        })
    return result


@router.get("/supported-models")
async def get_supported_models():
    """获取支持的预测模型列表"""
    return {
        'models': [
            {
                'name': 'Kronos-mini',
                'description': '轻量级 K 线预测模型',
                'max_context': 2048,
                'default': True
            }
        ]
    }
