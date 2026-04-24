"""
Market Data Module Tests
测试新增的数据服务功能
"""

import sys
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.market_data import (
    MarketData,
    get_financial_service,
    get_industry_service,
    get_valuation_service,
    get_capital_flow_service,
    get_financial_statements,
    get_valuation,
    get_capital_flow
)


def test_financial_service():
    """测试财务数据服务"""
    print("\n" + "="*60)
    print("测试财务数据服务")
    print("="*60)
    
    service = get_financial_service()
    symbol = "600519"  # 贵州茅台
    
    # 测试获取三大报表
    print(f"\n获取 {symbol} 的三大财务报表...")
    statements = get_financial_statements(symbol, report_type="yearly")
    
    if statements:
        print(f"✅ 资产负债表：{len(statements['balance_sheet'])} 条记录")
        print(f"✅ 利润表：{len(statements['income_statement'])} 条记录")
        print(f"✅ 现金流量表：{len(statements['cash_flow'])} 条记录")
    else:
        print("❌ 获取财务报表失败")
    
    # 测试获取财务指标
    print(f"\n获取 {symbol} 的财务指标...")
    indicators = service.get_financial_indicators(symbol)
    if not indicators.empty:
        print(f"✅ 财务指标：{len(indicators)} 条记录")
    else:
        print("❌ 获取财务指标失败")
    
    # 测试获取多年财务数据
    print(f"\n获取 {symbol} 近 5 年财务数据...")
    multi_year = service.get_multi_year_financials(symbol, years=5)
    if multi_year:
        print(f"✅ 覆盖年份：{multi_year['years_covered']} 年")
        if 'growth_rates' in multi_year:
            print(f"   营收 CAGR: {multi_year['growth_rates'].get('revenue_cagr', 0):.2%}")
            print(f"   净利润 CAGR: {multi_year['growth_rates'].get('net_profit_cagr', 0):.2%}")
    else:
        print("❌ 获取多年财务数据失败")


def test_industry_service():
    """测试行业分析服务"""
    print("\n" + "="*60)
    print("测试行业分析服务")
    print("="*60)
    
    service = get_industry_service()
    
    # 测试获取行业列表
    print("\n获取行业列表...")
    industry_list = service.get_industry_list("sw")
    if not industry_list.empty:
        print(f"✅ 行业数量：{len(industry_list)}")
        print(f"   示例：{industry_list.iloc[0]['板块名称'] if '板块名称' in industry_list.columns else 'N/A'}")
    else:
        print("❌ 获取行业列表失败")
    
    # 测试获取行业信息
    industry_name = "白酒"
    print(f"\n获取 {industry_name} 行业信息...")
    industry_data = service.get_industry_quote(industry_name)
    if not industry_data.empty:
        print(f"✅ {industry_name} 行业行情获取成功")
    else:
        print(f"❌ 获取 {industry_name} 行业信息失败")
    
    # 测试获取股票所属行业
    symbol = "600519"
    print(f"\n获取 {symbol} 所属行业...")
    industry = service.get_stock_industry(symbol)
    if industry:
        print(f"✅ {symbol} 所属行业：{industry}")
    else:
        print(f"❌ 获取 {symbol} 所属行业失败")


def test_valuation_service():
    """测试估值分析服务"""
    print("\n" + "="*60)
    print("测试估值分析服务")
    print("="*60)
    
    service = get_valuation_service()
    symbol = "600519"
    
    # 测试获取估值指标
    print(f"\n获取 {symbol} 估值指标...")
    valuation = get_valuation(symbol)
    if valuation:
        print(f"✅ PE: {valuation.get('pe', 0):.2f}")
        print(f"✅ PB: {valuation.get('pb', 0):.2f}")
    else:
        print("❌ 获取估值指标失败")
    
    # 测试 PE 分位点
    print(f"\n计算 {symbol} PE 分位点...")
    pe_percentile = service.calculate_pe_percentile(symbol, years=5)
    if pe_percentile:
        print(f"✅ 当前 PE: {pe_percentile.get('current_pe', 0):.2f}")
        print(f"✅ 分位点：{pe_percentile.get('percentile', 0):.1f}%")
        print(f"✅ 历史中位数：{pe_percentile.get('pe_median', 0):.2f}")
    else:
        print("❌ 计算 PE 分位点失败")
    
    # 测试估值区间
    print(f"\n获取 {symbol} 估值区间...")
    valuation_range = service.get_valuation_range(symbol)
    if valuation_range:
        print(f"✅ 估值水平：{valuation_range.get('valuation_level', 'N/A')}")
        print(f"✅ 建议：{valuation_range.get('suggestion', 'N/A')}")
    else:
        print("❌ 获取估值区间失败")


def test_capital_flow_service():
    """测试资金流向服务"""
    print("\n" + "="*60)
    print("测试资金流向服务")
    print("="*60)
    
    service = get_capital_flow_service()
    symbol = "600519"
    
    # 测试综合分析
    print(f"\n综合分析 {symbol} 资金流向...")
    flow_analysis = get_capital_flow(symbol)
    if flow_analysis:
        main_force = flow_analysis.get('main_force', {})
        print(f"✅ 主力净流入：{main_force.get('main_force_net_inflow', 0):.2f} 万元")
        print(f"✅ 资金流信号：{flow_analysis.get('overall_signal', 'N/A')}")
    else:
        print("❌ 综合分析资金流失败")
    
    # 测试北向资金持股
    print(f"\n获取 {symbol} 北向资金持股...")
    northbound = service.get_northbound_flow(symbol)
    if not northbound.empty:
        print(f"✅ 北向资金持股：{len(northbound)} 条记录")
    else:
        print("❌ 获取北向资金持股失败")
    
    # 测试龙虎榜
    print(f"\n获取 {symbol} 龙虎榜数据...")
    dragon_tiger = service.get_dragon_tiger_list(symbol)
    if not dragon_tiger.empty:
        print(f"✅ 龙虎榜：{len(dragon_tiger)} 条记录")
    else:
        print("❌ 获取龙虎榜数据失败")


def test_complete_analysis():
    """完整分析示例"""
    print("\n" + "="*60)
    print("完整股票分析示例 - 贵州茅台 (600519)")
    print("="*60)
    
    md = MarketData()
    financial = get_financial_service()
    valuation = get_valuation_service()
    capital_flow = get_capital_flow_service()
    
    symbol = "600519"
    
    # 1. 基本信息
    print("\n📊 基本信息")
    info = md.get_stock_info(symbol)
    print(f"股票名称：{info.name}")
    print(f"所属行业：{info.industry}")
    print(f"市盈率：{info.pe_ratio:.2f}")
    
    # 2. 财务数据
    print("\n💰 财务数据")
    financials = financial.get_multi_year_financials(symbol, years=5)
    if financials and 'growth_rates' in financials:
        print(f"营收 CAGR: {financials['growth_rates'].get('revenue_cagr', 0):.2%}")
        print(f"净利润 CAGR: {financials['growth_rates'].get('net_profit_cagr', 0):.2%}")
    
    # 3. 估值分析
    print("\n📈 估值分析")
    pe_percentile = valuation.calculate_pe_percentile(symbol, years=5)
    if pe_percentile:
        print(f"当前 PE: {pe_percentile['current_pe']:.2f}")
        print(f"历史分位：{pe_percentile['percentile']:.1f}%")
        print(f"估值水平：{valuation.get_valuation_range(symbol).get('valuation_level', 'N/A')}")
    
    # 4. 资金流向
    print("\n💵 资金流向")
    flow = capital_flow.analyze_capital_flow(symbol)
    if flow:
        print(f"综合信号：{flow.get('overall_signal', 'N/A')}")
        if flow.get('northbound'):
            print(f"北向持股：{flow['northbound'].get('holding_ratio', 0):.2f}%")
        if flow.get('institutional'):
            print(f"机构数量：{flow['institutional'].get('institution_count', 0)}")
    
    print("\n" + "="*60)
    print("分析完成！")
    print("="*60)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Market Data 模块功能测试")
    print("="*60)
    
    try:
        # 运行所有测试
        test_financial_service()
        test_industry_service()
        test_valuation_service()
        test_capital_flow_service()
        test_complete_analysis()
        
        print("\n✅ 所有测试完成！")
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误：{e}")
        import traceback
        traceback.print_exc()
