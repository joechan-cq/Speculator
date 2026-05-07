"""
Industry Data Test
行业数据测试
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, project_root)

from src.market_data.industry_data import IndustryDataService


def test_get_industry_list():
    """测试获取行业板块列表"""
    print("\n" + "="*60)
    print("测试：get_industry_list - 获取行业板块列表")
    print("="*60)
    
    industry = IndustryDataService()
    
    print("\n获取新浪行业分类列表...")
    data_list = industry.get_industry_list()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个行业")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n前 10 个行业:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"{i}. {item.get('板块', 'N/A')} - "
                  f"涨跌幅：{item.get('涨跌幅', 0):.2f}% "
                  f"(公司家数：{item.get('公司家数', 0)})")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_industry_quote():
    """测试获取行业行情"""
    print("\n" + "="*60)
    print("测试：get_industry_quote - 获取行业行情")
    print("="*60)
    
    industry = IndustryDataService()
    
    # 测试获取白酒行业行情
    industry_name = "白酒"
    print(f"\n测试行业：{industry_name}")
    data_list = industry.get_industry_quote(industry_name)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n实时行情数据:")
        for item in data_list:
            print(f"  行业名称：{item.get('行业名称', 'N/A')}")
            print(f"  今开：{item.get('今开', 'N/A')}")
            print(f"  昨收：{item.get('昨收', 'N/A')}")
            print(f"  最高：{item.get('最高', 'N/A')}")
            print(f"  最低：{item.get('最低', 'N/A')}")
            print(f"  板块涨幅：{item.get('板块涨幅', 'N/A')}")
            print(f"  成交量：{item.get('成交量 (万手)', 'N/A')} 万手")
            print(f"  成交额：{item.get('成交额 (亿)', 'N/A')} 亿")
            print(f"  资金净流入：{item.get('资金净流入 (亿)', 'N/A')} 亿")
            print(f"  涨跌家数：{item.get('涨跌家数', 'N/A')}")
            print(f"  涨幅排名：{item.get('涨幅排名', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list

def test_get_industry_fund_flow():
    """测试获取行业资金流"""
    print("\n" + "="*60)
    print("测试：get_industry_fund_flow - 获取行业资金流")
    print("="*60)
    
    industry = IndustryDataService()
    
    # 测试获取即时行业资金流
    rank_type = "即时"
    print(f"\n测试类型：{rank_type}")
    data_list = industry.get_industry_fund_flow(rank_type)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个行业")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n前 10 个行业资金流:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"{i}. {item}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_industry_rank():
    """测试获取行业排行榜"""
    print("\n" + "="*60)
    print("测试：get_industry_rank - 获取行业排行榜")
    print("="*60)
    
    industry = IndustryDataService()
    
    # 测试获取涨幅榜
    rank_type = "rise"
    print(f"\n测试类型：{rank_type} (涨幅榜)")
    data_list = industry.get_industry_rank(rank_type)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个行业")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n前 10 个行业:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"{i}. {item.get('板块名称', 'N/A')} - "
                  f"涨跌幅：{item.get('涨跌幅', 'N/A')}% "
                  f"最新价：{item.get('最新价', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_industry_fund_flow_rank():
    """测试获取行业资金流排行榜"""
    print("\n" + "="*60)
    print("测试：get_industry_fund_flow_rank - 获取行业资金流排行榜")
    print("="*60)
    
    industry = IndustryDataService()
    
    print(f"\n获取行业资金流排行榜...")
    data_list = industry.get_industry_fund_flow_rank()
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 个行业")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n前 10 个行业:")
        for i, item in enumerate(data_list[:10], 1):
            print(f"{i}. {item.get('行业名称', 'N/A')} - "
                  f"主力净流入：{item.get('主力净流入', 'N/A')}亿 "
                  f"公司家数：{item.get('公司家数', 'N/A')}")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def test_get_stock_industry():
    """测试获取股票所属行业"""
    print("\n" + "="*60)
    print("测试：get_stock_industry - 获取股票所属行业")
    print("="*60)
    
    industry = IndustryDataService()
    
    # 测试获取贵州茅台的行业信息
    test_symbols = ["600519", "000858", "300750"]
    
    for symbol in test_symbols:
        print(f"\n测试股票：{symbol}")
        industry_name = industry.get_stock_industry(symbol)
        
        if industry_name:
            print(f"✓ 获取成功：{industry_name}")
        else:
            print(f"✗ 获取失败或无行业信息")
    
    return industry_name


def test_get_industry_kline():
    """测试获取行业 K 线数据"""
    print("\n" + "="*60)
    print("测试：get_industry_kline - 获取行业 K 线数据")
    print("="*60)
    
    industry = IndustryDataService()
    
    # 测试获取白酒行业日 K 线
    industry_name = "白酒Ⅱ"
    days = 30
    
    print(f"\n测试行业：{industry_name}")
    print(f"天数：{days}")
    
    data_list = industry.get_industry_kline(industry_name, days)
    
    if data_list and len(data_list) > 0:
        print(f"✓ 获取成功，共 {len(data_list)} 条记录")
        print(f"\n数据字段：{list(data_list[0].keys())}")
        print(f"\n最近 5 条记录:")
        for i, item in enumerate(data_list[-5:], 1):
            print(f"{i}. {item.get('date', 'N/A')} - "
                  f"开盘：{item.get('open', 'N/A')} "
                  f"收盘：{item.get('close', 'N/A')} "
                  f"涨跌幅：{item.get('change', 'N/A')}%")
    else:
        print("✗ 获取失败或数据为空")
    
    return data_list


def run_all_tests():
    """运行所有测试"""
    print("="*60)
    print("开始测试 IndustryDataService")
    print("="*60)
    
    tests = [
        # ("1. 行业板块列表", test_get_industry_list),
        # ("2. 行业行情", test_get_industry_quote),
        # ("3. 行业资金流", test_get_industry_fund_flow),
        # ("4. 行业排行榜", test_get_industry_rank),
        # ("5. 行业资金流排行榜", test_get_industry_fund_flow_rank),
        # ("6. 股票所属行业", test_get_stock_industry),
        ("7. 行业 K 线数据", test_get_industry_kline),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result is not None))
        except Exception as e:
            print(f"\n✗ {name} 测试失败：{e}")
            results.append((name, False))
    
    # 打印测试总结
    print("\n" + "="*60)
    print("测试总结")
    print("="*60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for name, success in results:
        status = "✓ 通过" if success else "✗ 失败"
        print(f"{name}: {status}")
    
    print(f"\n总计：{passed}/{total} 个测试通过")
    print("="*60)


if __name__ == "__main__":
    run_all_tests()
