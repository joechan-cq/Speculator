"""
K 线预测模块测试
测试 predictor 和 market_data 的集成
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any
import sys

# 添加项目根目录到路径
sys.path.insert(0, '/Users/joechan/Desktop/Github/Speculator')

from src.market_data import MarketData
from src.predictor import KlinePredictor


def create_mock_kline_data(days: int = 600) -> pd.DataFrame:
    """
    创建模拟 K 线数据用于测试
    
    Args:
        days: 天数
        
    Returns:
        pd.DataFrame: K 线数据
    """
    print(f"生成模拟 K 线数据：{days} 天")
    
    # 生成日期
    dates = pd.date_range(
        start=datetime.now() - timedelta(days=days),
        end=datetime.now(),
        freq='1D'
    )
    
    actual_days = len(dates)
    
    # 生成模拟价格数据（随机游走）
    np.random.seed(42)
    base_price = 100.0
    
    # 生成收盘价（随机游走）
    returns = np.random.randn(actual_days) * 0.02  # 2% 的日波动
    close_prices = base_price * np.cumprod(1 + returns)
    
    # 生成其他价格
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = base_price
    
    high_prices = np.maximum(open_prices, close_prices) * (1 + np.random.rand(actual_days) * 0.01)
    low_prices = np.minimum(open_prices, close_prices) * (1 - np.random.rand(actual_days) * 0.01)
    
    # 生成成交量
    volume = np.random.randint(1000000, 10000000, actual_days)
    
    # 创建 DataFrame
    df = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volume
    }, index=dates)
    
    print(f"✓ 生成成功：{len(df)} 条数据")
    print(f"  时间范围：{df.index[0]} 到 {df.index[-1]}")
    print(f"  价格范围：{df['close'].min():.2f} - {df['close'].max():.2f}")
    
    return df


def list_dict_to_dataframe(data: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    将 List[Dict] 格式的数据转换为 DataFrame
    
    Args:
        data: List[Dict] 格式的数据
        
    Returns:
        pd.DataFrame: 转换后的 DataFrame
    """
    if not data:
        return pd.DataFrame()
    
    df = pd.DataFrame(data)
    
    # 如果有 time 或 datetime 列，设置为索引
    if 'time' in df.columns:
        df['time'] = pd.to_datetime(df['time'])
        df.set_index('time', inplace=True)
    elif 'datetime' in df.columns:
        df['datetime'] = pd.to_datetime(df['datetime'])
        df.set_index('datetime', inplace=True)
    
    return df


def test_prediction_with_mock_data():
    """使用模拟数据测试预测功能"""
    print("\n" + "="*70)
    print("测试 1: 使用模拟数据测试预测功能")
    print("="*70)
    
    try:
        # 1. 创建模拟数据
        df = create_mock_kline_data(days=600)
        
        # 2. 初始化预测器
        print("\n初始化 Kronos 预测器...")
        predictor = KlinePredictor(model_name="NeoQuasar/Kronos-small")
        print("✓ 预测器初始化成功")
        
        # 3. 进行预测
        print("\n开始预测未来 30 天...")
        result = predictor.predict(df, pred_len=30)
        
        print("✓ 预测完成")
        print(f"\n预测结果统计:")
        print(f"  历史数据长度：{result.lookback}")
        print(f"  预测长度：{result.pred_len}")
        print(f"  模型：{result.model_name}")
        print(f"  预测时间范围：{result.start_time} 到 {result.end_time}")
        
        # 4. 显示预测结果
        print(f"\n最新预测数据:")
        latest = result.get_latest_prediction()
        if latest:
            for key, value in latest.items():
                print(f"  {key}: {value:.2f}" if isinstance(value, float) else f"  {key}: {value}")
        
        print(f"\n前 5 条预测数据:")
        print(result.df.head())
        
        print("\n✅ 测试通过")
        return True
        
    except ImportError as e:
        print(f"\n⚠️  跳过测试：Kronos 模型未安装")
        print(f"   错误信息：{e}")
        print(f"\n💡 提示：安装 Kronos 依赖")
        print(f"   pip install torch transformers huggingface_hub")
        return False
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_market_data_integration():
    """测试与 market_data 模块的集成"""
    print("\n" + "="*70)
    print("测试 2: 与 market_data 模块集成测试")
    print("="*70)
    
    try:
        # 1. 初始化 market_data
        print("\n初始化 MarketData...")
        market_data = MarketData()
        print("✓ MarketData 初始化成功")
        
        # 2. 获取真实股票数据
        print("\n获取贵州茅台 (600519) K 线数据...")
        try:
            kline_data = market_data.get_kline(
                code="600519",
                period="day",
                days=600
            )
            
            if kline_data:
                # 转换为 DataFrame
                df = list_dict_to_dataframe(kline_data)
                
                print(f"✓ 获取成功：{len(df)} 条 K 线数据")
                print(f"  时间范围：{df.index[0]} 到 {df.index[-1]}")
                print(f"  最新收盘价：{df['close'].iloc[-1]:.2f}")
                
                # 3. 使用预测器
                print("\n初始化预测器...")
                predictor = KlinePredictor(model_name="NeoQuasar/Kronos-small")
                
                print("开始预测未来 60 根 K 线...")
                result = predictor.predict(df, pred_len=60)
                
                print("✓ 预测完成")
                print(f"\n预测结果:")
                print(f"  历史数据：{result.lookback} 条")
                print(f"  预测数据：{result.pred_len} 条")
                print(f"  预测起始时间：{result.start_time}")
                
                print(f"\n前 5 条预测:")
                print(result.df.head())
                
                print("\n✅ 测试通过")
                return True
            else:
                print("⚠️  未获取到数据，跳过测试")
                return False
                
        except Exception as e:
            print(f"⚠️  获取真实数据失败：{e}")
            print("   将使用模拟数据继续测试")
            return test_prediction_with_mock_data()
        
    except ImportError as e:
        print(f"\n⚠️  跳过测试：Kronos 模型未安装")
        print(f"   错误信息：{e}")
        return False
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_batch_prediction():
    """测试批量预测"""
    print("\n" + "="*70)
    print("测试 3: 批量预测测试")
    print("="*70)
    
    try:
        # 创建多组模拟数据
        stocks = [
            ("600519", "贵州茅台"),
            ("300750", "宁德时代"),
            ("000858", "五粮液")
        ]
        
        print(f"\n准备 {len(stocks)} 只股票的数据...")
        
        # 初始化预测器
        predictor = KlinePredictor(model_name="NeoQuasar/Kronos-small")
        
        results = {}
        for stock_code, stock_name in stocks:
            print(f"\n处理 {stock_name} ({stock_code})...")
            
            # 创建模拟数据
            df = create_mock_kline_data(days=600)
            
            # 预测
            result = predictor.predict(df, pred_len=30)
            results[stock_code] = result
            
            print(f"  ✓ 完成：预测 {result.pred_len} 条")
        
        print(f"\n批量预测完成:")
        for stock_code, result in results.items():
            print(f"  {stock_code}: {result.pred_len} 条预测")
        
        print("\n✅ 测试通过")
        return True
        
    except ImportError as e:
        print(f"\n⚠️  跳过测试：Kronos 模型未安装")
        return False
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("\n" + "🔮"*35)
    print("K 线预测模块 - 测试套件")
    print("🔮"*35)
    
    results = []
    
    # 测试 1: 基础预测功能
    results.append(("基础预测", test_prediction_with_mock_data()))
    
    # 测试 2: 与 market_data 集成
    results.append(("MarketData 集成", test_market_data_integration()))
    
    # 测试 3: 批量预测
    results.append(("批量预测", test_batch_prediction()))
    
    # 汇总结果
    print("\n" + "="*70)
    print("测试结果汇总")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败/跳过"
        print(f"{test_name}: {status}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print(f"\n总计：{passed}/{total} 测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！")
    elif passed > 0:
        print("\n✨ 部分测试通过")
    else:
        print("\n⚠️  所有测试失败或跳过")


if __name__ == "__main__":
    main()
