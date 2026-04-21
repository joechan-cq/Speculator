"""
测试预测 API
"""
import requests
import json

API_BASE = "http://localhost:8188"

def test_predict():
    """测试预测接口"""
    url = f"{API_BASE}/api/predictor/predict"
    
    data = {
        "stock_code": "600519",
        "pred_len": 30,
        "lookback_days": 365,
        "temperature": 1.0,
        "top_p": 0.9
    }
    
    print(f"📊 正在测试预测 API...")
    print(f"URL: {url}")
    print(f"请求数据：{json.dumps(data, indent=2)}")
    
    try:
        response = requests.post(url, json=data)
        response.raise_for_status()
        
        result = response.json()
        
        print(f"\n✅ 响应状态：{response.status_code}")
        print(f"预测成功：{result.get('success', False)}")
        print(f"股票代码：{result.get('stock_code')}")
        print(f"历史数据：{result.get('lookback')} 条")
        print(f"预测数据：{result.get('pred_len')} 条")
        print(f"模型：{result.get('model_name')}")
        
        if result.get('prediction_data'):
            print(f"\n最新预测:")
            latest = result['prediction_data'][-1]
            print(f"  日期：{latest['date']}")
            print(f"  开盘：{latest['open']}")
            print(f"  收盘：{latest['close']}")
            print(f"  最高：{latest['high']}")
            print(f"  最低：{latest['low']}")
        
        return True
        
    except requests.exceptions.ConnectionError:
        print("\n❌ 连接失败：无法连接到 API 服务器")
        print("请确保后端服务正在运行：python -m src.services.api.app")
        return False
    except requests.exceptions.HTTPError as e:
        print(f"\n❌ HTTP 错误：{e}")
        print(f"响应内容：{response.text}")
        return False
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        return False


if __name__ == "__main__":
    print("="*70)
    print("🔮 K 线预测 API 测试")
    print("="*70)
    
    success = test_predict()
    
    if success:
        print("\n✅ 测试完成！")
    else:
        print("\n⚠️  测试未完成")
