"""一键运行所有 tool 可用性验证"""
import subprocess, sys, os

scripts = [
    "test_market_data_tool.py",
    "test_financial_data_tool.py",
    "test_industry_tool.py",
    "test_valuation_tool.py",
    "test_smart_news_tool.py",
    # "test_kline_predictor_tool.py",  # 需要加载模型，默认跳过；如需验证请取消注释
]

here = os.path.dirname(__file__)
for s in scripts:
    print(f"\n{'='*60}")
    subprocess.run([sys.executable, os.path.join(here, s)])
