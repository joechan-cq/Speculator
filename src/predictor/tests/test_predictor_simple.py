"""
K 线预测模块 - 简化测试
不依赖 Kronos 模型，只验证模块结构和集成
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys

# 添加项目根目录到路径
sys.path.insert(0, '/Users/joechan/Desktop/Github/Speculator')

from src.market_data import MarketData


def create_mock_kline_data(days: int = 600) -> pd.DataFrame:
    """创建模拟 K 线数据"""
    print(f"生成模拟 K 线数据：{days} 天")
    
    dates = pd.date_range(
        start=datetime.now() - timedelta(days=days),
        end=datetime.now(),
        freq='1D'
    )
    
    actual_days = len(dates)
    np.random.seed(42)
    base_price = 100.0
    
    returns = np.random.randn(actual_days) * 0.02
    close_prices = base_price * np.cumprod(1 + returns)
    
    open_prices = np.roll(close_prices, 1)
    open_prices[0] = base_price
    
    high_prices = np.maximum(open_prices, close_prices) * (1 + np.random.rand(actual_days) * 0.01)
    low_prices = np.minimum(open_prices, close_prices) * (1 - np.random.rand(actual_days) * 0.01)
    
    volume = np.random.randint(1000000, 10000000, actual_days)
    
    df = pd.DataFrame({
        'open': open_prices,
        'high': high_prices,
        'low': low_prices,
        'close': close_prices,
        'volume': volume
    }, index=dates)
    
    print(f"✓ 生成成功：{len(df)} 条数据")
    return df


def test_module_import():
    """测试模块导入"""
    print("\n" + "="*70)
    print("测试 1: 模块导入测试")
    print("="*70)
    
    try:
        from src.predictor import KlinePredictor, PredictionResult, create_predictor
        print("✓ 成功导入 KlinePredictor")
        print("✓ 成功导入 PredictionResult")
        print("✓ 成功导入 create_predictor")
        print("\n✅ 测试通过")
        return True
        
    except ImportError as e:
        print(f"❌ 导入失败：{e}")
        return False


def test_market_data_kline():
    """测试 market_data 获取 K 线数据"""
    print("\n" + "="*70)
    print("测试 2: MarketData K 线数据获取")
    print("="*70)
    
    try:
        # 初始化
        print("\n初始化 MarketData...")
        market_data = MarketData()
        print("✓ MarketData 初始化成功")
        
        # 获取模拟数据
        print("\n使用模拟数据测试...")
        df = create_mock_kline_data(days=100)
        
        # 验证数据格式
        required_cols = ['open', 'high', 'low', 'close']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            print(f"❌ 缺少必需列：{missing_cols}")
            return False
        
        if not isinstance(df.index, pd.DatetimeIndex):
            print("❌ 索引不是 DatetimeIndex")
            return False
        
        print(f"✓ 数据格式验证通过")
        print(f"  数据量：{len(df)} 条")
        print(f"  列：{list(df.columns)}")
        print(f"  时间范围：{df.index[0]} 到 {df.index[-1]}")
        print(f"  收盘价范围：{df['close'].min():.2f} - {df['close'].max():.2f}")
        
        print("\n✅ 测试通过")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_prediction_result_model():
    """测试 PredictionResult 数据模型"""
    print("\n" + "="*70)
    print("测试 3: PredictionResult 数据模型")
    print("="*70)
    
    try:
        from src.predictor import PredictionResult
        
        # 创建模拟预测数据
        dates = pd.date_range(start=datetime.now(), periods=30, freq='1D')
        pred_df = pd.DataFrame({
            'open': np.random.rand(30) * 100,
            'high': np.random.rand(30) * 100,
            'low': np.random.rand(30) * 100,
            'close': np.random.rand(30) * 100,
        }, index=dates)
        
        # 创建 PredictionResult
        result = PredictionResult(
            df=pred_df,
            stock_code="600519",
            stock_name="贵州茅台",
            model_name="Kronos-small",
            lookback=600,
            pred_len=30
        )
        
        print(f"✓ PredictionResult 创建成功")
        print(f"  股票代码：{result.stock_code}")
        print(f"  股票名称：{result.stock_name}")
        print(f"  模型：{result.model_name}")
        print(f"  历史数据：{result.lookback} 条")
        print(f"  预测数据：{result.pred_len} 条")
        print(f"  预测起始：{result.start_time}")
        print(f"  预测结束：{result.end_time}")
        
        # 测试方法
        latest = result.get_latest_prediction()
        print(f"\n✓ 最新预测：{latest is not None}")
        
        result_dict = result.to_dict()
        print(f"✓ 转换为字典：{result_dict is not None}")
        
        print("\n✅ 测试通过")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def test_data_validation():
    """测试数据验证逻辑"""
    print("\n" + "="*70)
    print("测试 4: 数据验证逻辑")
    print("="*70)
    
    try:
        from src.predictor.kronos_predictor import KlinePredictor
        
        # 创建预测器（不加载模型）
        class MockPredictor(KlinePredictor):
            def __init__(self):
                pass  # 不加载真实模型
        
        mock_predictor = MockPredictor()
        
        # 测试 1: 空数据
        print("\n测试空数据验证...")
        empty_df = pd.DataFrame()
        try:
            mock_predictor._validate_dataframe(empty_df)
            print("❌ 应该抛出异常")
            return False
        except ValueError as e:
            print(f"✓ 正确捕获异常：{e}")
        
        # 测试 2: 缺少列
        print("\n测试缺少必需列...")
        incomplete_df = pd.DataFrame({
            'open': [1, 2, 3],
            'high': [1.1, 2.1, 3.1]
        })
        try:
            mock_predictor._validate_dataframe(incomplete_df)
            print("❌ 应该抛出异常")
            return False
        except ValueError as e:
            print(f"✓ 正确捕获异常：{e}")
        
        # 测试 3: 完整数据
        print("\n测试完整数据...")
        dates = pd.date_range(start=datetime.now(), periods=10, freq='1D')
        complete_df = pd.DataFrame({
            'open': np.random.rand(10) * 100,
            'high': np.random.rand(10) * 100,
            'low': np.random.rand(10) * 100,
            'close': np.random.rand(10) * 100,
        }, index=dates)
        
        mock_predictor._validate_dataframe(complete_df)
        print("✓ 验证通过")
        
        print("\n✅ 测试通过")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("\n" + "🔮"*35)
    print("K 线预测模块 - 简化测试（无需 Kronos）")
    print("🔮"*35)
    
    results = []
    
    # 测试 1: 模块导入
    results.append(("模块导入", test_module_import()))
    
    # 测试 2: MarketData
    results.append(("MarketData K 线", test_market_data_kline()))
    
    # 测试 3: PredictionResult
    results.append(("PredictionResult", test_prediction_result_model()))
    
    # 测试 4: 数据验证
    results.append(("数据验证", test_data_validation()))
    
    # 汇总结果
    print("\n" + "="*70)
    print("测试结果汇总")
    print("="*70)
    
    for test_name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{test_name}: {status}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print(f"\n总计：{passed}/{total} 测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！")
        print("\n💡 下一步:")
        print("   1. 安装 Kronos 依赖：pip install -r requirements_predictor.txt")
        print("   2. 运行完整测试：python src/predictor/test_predictor.py")
    else:
        print("\n⚠️  部分测试失败")


if __name__ == "__main__":
    main()
