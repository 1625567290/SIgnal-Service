# precision_demo.py
# 动态精度处理演示脚本

from precision_utils import smart_round_by_type, format_number, get_decimal_places

def demo_dynamic_precision():
    """演示动态精度处理的效果"""
    
    print("=" * 60)
    print("🎯 动态精度处理演示")
    print("=" * 60)
    
    # 场景1: 价格精度跟随输入参数
    print("\n📊 场景1: 价格精度跟随输入参数")
    print("-" * 40)
    
    test_cases = [
        {
            "name": "外汇对 (5位小数)",
            "input_prices": [1.23456, 1.23789],
            "calculated_value": 1.234567890123456
        },
        {
            "name": "黄金 (2位小数)", 
            "input_prices": [2320.12, 2315.50],
            "calculated_value": 2317.891234567890
        },
        {
            "name": "日元对 (3位小数)",
            "input_prices": [150.123, 149.876],
            "calculated_value": 150.123456789012
        },
        {
            "name": "整数价格",
            "input_prices": [100, 95],
            "calculated_value": 97.123456789
        }
    ]
    
    for case in test_cases:
        print(f"\n{case['name']}:")
        print(f"  输入参考: {case['input_prices']}")
        print(f"  原始计算值: {case['calculated_value']}")
        
        # 检测输入精度
        max_places = max(get_decimal_places(p) for p in case['input_prices'])
        print(f"  检测到最大小数位: {max_places}")
        
        # 应用动态精度
        result = smart_round_by_type(case['calculated_value'], 'price', case['input_prices'])
        print(f"  智能处理结果: {result}")
        print(f"  格式化显示: {format_number(result, case['input_prices'])}")
    
    # 场景2: 评分精度处理
    print("\n\n🏆 场景2: 评分精度处理")
    print("-" * 40)
    
    score_cases = [
        {
            "name": "高精度评分参考",
            "references": [6.1234, 7.5678],
            "calculated": 8.123456789
        },
        {
            "name": "低精度评分参考",
            "references": [6.1, 7.5],
            "calculated": 8.123456789
        },
        {
            "name": "整数评分参考",
            "references": [6, 7],
            "calculated": 8.123456789
        }
    ]
    
    for case in score_cases:
        print(f"\n{case['name']}:")
        print(f"  参考评分: {case['references']}")
        print(f"  计算评分: {case['calculated']}")
        result = smart_round_by_type(case['calculated'], 'score', case['references'])
        print(f"  智能处理: {result}")
    
    # 场景3: 货币金额处理
    print("\n\n💰 场景3: 货币金额处理")
    print("-" * 40)
    
    currency_cases = [
        {
            "name": "美元账户",
            "account_equity": 10000.50,
            "calculated_risk": 234.56789123
        },
        {
            "name": "欧元账户",
            "account_equity": 8500.1234,
            "calculated_risk": 187.891234567
        },
        {
            "name": "整数账户",
            "account_equity": 5000,
            "calculated_risk": 125.123456789
        }
    ]
    
    for case in currency_cases:
        print(f"\n{case['name']}:")
        print(f"  账户资金: {case['account_equity']}")
        print(f"  计算风险: {case['calculated_risk']}")
        result = smart_round_by_type(case['calculated_risk'], 'currency', [case['account_equity']])
        print(f"  智能处理: {result}")
    
    # 场景4: 对比传统固定精度
    print("\n\n⚖️  场景4: 传统固定精度 vs 动态精度对比")
    print("-" * 40)
    
    comparison_value = 1.234567890123456
    input_refs = [1.23, 4.5678]
    
    print(f"原始值: {comparison_value}")
    print(f"输入参考: {input_refs}")
    print(f"传统固定2位: {round(comparison_value, 2)}")
    print(f"传统固定4位: {round(comparison_value, 4)}")
    print(f"动态精度处理: {smart_round_by_type(comparison_value, 'price', input_refs)}")
    
    print("\n" + "=" * 60)
    print("✅ 动态精度处理的优势:")
    print("   • 根据输入参数自动调整精度")
    print("   • 避免无意义的过多小数位")
    print("   • 保持数据一致性和可读性")
    print("   • 适应不同交易品种的报价习惯")
    print("=" * 60)

if __name__ == "__main__":
    demo_dynamic_precision()
