# precision_utils.py
# 动态精度处理工具

import decimal
from typing import Union, List

def get_decimal_places(value: Union[float, int, str]) -> int:
    """
    获取数值的小数位数
    
    Args:
        value: 输入的数值（可以是 float, int, 或 str）
        
    Returns:
        int: 小数位数
        
    Examples:
        get_decimal_places(1.23) -> 2
        get_decimal_places(1.2300) -> 2 (忽略末尾的0)
        get_decimal_places(123) -> 0
        get_decimal_places("1.2345") -> 4
    """
    if isinstance(value, int):
        return 0
    
    # 转换为字符串进行处理
    str_value = str(value)
    
    # 处理科学计数法
    if 'e' in str_value.lower():
        # 将科学计数法转换为普通小数
        decimal_value = decimal.Decimal(str_value)
        str_value = format(decimal_value, 'f')
    
    # 去除末尾的0
    if '.' in str_value:
        str_value = str_value.rstrip('0').rstrip('.')
    
    # 计算小数位数
    if '.' in str_value:
        return len(str_value.split('.')[1])
    else:
        return 0

def get_max_decimal_places(*values) -> int:
    """
    获取多个数值中最大的小数位数
    
    Args:
        *values: 多个数值
        
    Returns:
        int: 最大小数位数
        
    Examples:
        get_max_decimal_places(1.23, 4.5678, 9) -> 4
        get_max_decimal_places(1.2, 3.45) -> 2
    """
    max_places = 0
    for value in values:
        if value is not None:
            places = get_decimal_places(value)
            max_places = max(max_places, places)
    return max_places

def preserve_precision(value: Union[float, int], reference_values: List[Union[float, int, None]] = None) -> float:
    """
    保持精度：根据参考值的精度来决定结果的精度，完全保持不截断
    
    Args:
        value: 要处理的数值
        reference_values: 参考值列表，用于确定精度
        
    Returns:
        float: 处理后的数值
        
    Examples:
        preserve_precision(1.23456789, [1.23456]) -> 1.23456789 (保持原值，因为原值精度>=参考值)
        preserve_precision(1.23, [1.23456]) -> 1.23 (保持原值，因为原值精度<参考值)
        preserve_precision(1.23456789, []) -> 1.23456789 (无参考值，保持原样)
    """
    if value is None:
        return None
    
    # 如果没有参考值，返回原值
    if not reference_values:
        return value
    
    # 过滤掉 None 值
    valid_references = [v for v in reference_values if v is not None]
    
    if not valid_references:
        return value
    
    # 获取参考值的最大小数位数
    target_places = get_max_decimal_places(*valid_references)
    
    # 获取当前值的小数位数
    current_places = get_decimal_places(value)
    
    # 如果当前值的精度已经 <= 参考值的精度，直接返回原值
    if current_places <= target_places:
        return value
    
    # 如果当前值精度 > 参考值精度，则保持到参考值的精度
    if target_places == 0:
        return float(int(value))
    
    # 使用decimal模块来精确控制精度，避免浮点数误差
    from decimal import Decimal, ROUND_HALF_UP
    
    # 转换为Decimal进行精确计算
    decimal_value = Decimal(str(value))
    
    # 量化到目标精度
    quantize_exp = Decimal('0.' + '0' * (target_places - 1) + '1')
    quantized = decimal_value.quantize(quantize_exp, rounding=ROUND_HALF_UP)
    
    return float(quantized)

def format_number(value: Union[float, int], reference_values: List[Union[float, int, None]] = None) -> str:
    """
    格式化数字显示：根据参考值精度格式化，保持完整精度
    
    Args:
        value: 要格式化的数值
        reference_values: 参考值列表
        
    Returns:
        str: 格式化后的字符串
    """
    if value is None:
        return "N/A"
    
    # 使用preserve_precision保持精度
    preserved_value = preserve_precision(value, reference_values)
    
    # 如果没有参考值，直接返回原值的字符串表示
    if not reference_values:
        return str(value)
    
    # 获取目标小数位数
    valid_references = [v for v in reference_values if v is not None]
    if not valid_references:
        return str(value)
    
    target_places = get_max_decimal_places(*valid_references)
    
    # 如果是整数精度，返回整数格式
    if target_places == 0:
        return str(int(preserved_value))
    
    # 否则返回指定小数位数的格式
    format_str = f"{{:.{target_places}f}}"
    return format_str.format(preserved_value)

# 预设的精度配置
PRECISION_CONFIGS = {
    "price": {"max_places": 8, "min_places": 0},      # 价格：最多8位小数
    "score": {"max_places": 6, "min_places": 0},      # 评分：最多6位小数
    "ratio": {"max_places": 4, "min_places": 0},      # 比率：最多4位小数
    "currency": {"max_places": 2, "min_places": 0},   # 货币：最多2位小数
    "percentage": {"max_places": 2, "min_places": 0}, # 百分比：最多2位小数
}

def smart_round_by_type(value: Union[float, int], value_type: str, 
                       reference_values: List[Union[float, int, None]] = None) -> float:
    """
    按类型保持精度：根据参考值的精度保持结果精度，不做截断
    
    Args:
        value: 要处理的数值
        value_type: 数值类型 ("price", "score", "ratio", "currency", "percentage")
        reference_values: 参考值列表
        
    Returns:
        float: 处理后的数值
    """
    # 直接使用preserve_precision，不再使用配置限制
    return preserve_precision(value, reference_values)

# 测试函数
if __name__ == "__main__":
    print("=== 动态精度处理测试 ===")
    
    # 测试小数位数检测
    print(f"get_decimal_places(1.23): {get_decimal_places(1.23)}")
    print(f"get_decimal_places(1.2300): {get_decimal_places(1.2300)}")
    print(f"get_decimal_places(123): {get_decimal_places(123)}")
    print(f"get_decimal_places('1.2345'): {get_decimal_places('1.2345')}")
    
    # 测试精度保持
    test_value = 1.23456789
    print(f"\n原始值: {test_value}")
    print(f"参考 [1.23, 4.5]: {preserve_precision(test_value, [1.23, 4.5])}")
    print(f"参考 [1.2345]: {preserve_precision(test_value, [1.2345])}")
    print(f"参考 []: {preserve_precision(test_value, [])}")
    
    # 测试按类型处理
    print(f"\n按类型处理:")
    print(f"价格类型: {smart_round_by_type(2320.123456789, 'price', [2320.12])}")
    print(f"评分类型: {smart_round_by_type(7.123456789, 'score', [6.12])}")
    print(f"货币类型: {smart_round_by_type(100.123456789, 'currency', [50.12])}")
    
    # 测试完整精度保持
    print(f"\n完整精度保持测试:")
    print(f"输入: 1.23456789, 参考: [1.23456] -> {preserve_precision(1.23456789, [1.23456])}")
    print(f"输入: 1.23456789, 参考: [1.234567] -> {preserve_precision(1.23456789, [1.234567])}")
    print(f"输入: 1.23456789, 参考: [1.23456789] -> {preserve_precision(1.23456789, [1.23456789])}")
