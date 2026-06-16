"""kline_predictor_tool 可用性验证（首次运行会加载模型，较慢）"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from src.agents.tools.kline_predictor_tool import KlinePredictorTool

SYMBOL = "600519"
tool = KlinePredictorTool()

def check(label, result):
    ok = bool(result) and "error" not in result
    status = "✅" if ok else "❌"
    print(f"{status} {label}: {str(result)[:120]}")

print("=== KlinePredictorTool ===")
print("（首次运行需加载模型，约需 10-30 秒）")
check("predict(daily,7)",       tool.predict(SYMBOL, pred_len=7, period="daily"))
check("quick_predict",          tool.quick_predict(SYMBOL))

if __name__ == "__main__":
    pass
