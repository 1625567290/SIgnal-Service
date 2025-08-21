# risk_calculator_api.py

# 1. 各品种的每点价值映射表
INSTRUMENTS_VALUE_PER_POINT = {
    # 加密 / 贵金属 / 指数 / 能源
    "BTCXAU": 1.0,
    "COPPER": 25.0,
    "ETHXAU": 1.0,
    "NAS100XAU": 1.0,
    "NGAS": 10.0,
    "SPX500XAU": 1.0,
    "UKOIL": 10.0,
    "USOIL": 10.0,
    "XAGUSD": 50.0,
    "XAUAUD": 100.0,
    "XAUBRT": 1.0,
    "XAUCHF": 100.0,
    "XAUCNH": 100.0,
    "XAUCOP": 1.0,
    "XAUEUR": 100.0,
    "XAUGBP": 100.0,
    "XAUHKD": 100.0,
    "XAUJPY": 100.0,
    "XAUSGD": 100.0,
    "XAUUSD": 100.0,
    "XAUWTI": 1.0,
    "XAUXAG": 1.0,
    "XAUXPD": 1.0,
    "XAUXPT": 1.0,
    "XPDUSD": 100.0,
    "XPTUSD": 100.0,

    # 外汇主要货币对（假设标准合约规模）
    "AUDCAD": 10.0,
    "AUDCHF": 10.0,
    "AUDJPY": 10.0,
    "AUDNZD": 10.0,
    "AUDUSD": 10.0,
    "CADCHF": 10.0,
    "CADJPY": 10.0,
    "CHFJPY": 10.0,
    "DXY": 10.0,
    "EURAUD": 10.0,
    "EURCAD": 10.0,
    "EURCHF": 10.0,
    "EURGBP": 10.0,
    "EURJPY": 10.0,
    "EURNOK": 10.0,
    "EURNZD": 10.0,
    "EURSEK": 10.0,
    "EURTRY": 10.0,
    "EURUSD": 10.0,
    "GBPAUD": 10.0,
    "GBPCAD": 10.0,
    "GBPCHF": 10.0,
    "GBPJPY": 10.0,
    "GBPNZD": 10.0,
    "GBPUSD": 10.0,
    "NZDCAD": 10.0,
    "NZDCHF": 10.0,
    "NZDJPY": 10.0,
    "NZDUSD": 10.0,
    "TRYJPY": 10.0,
    "USDARS": 10.0,
    "USDBRL": 10.0,
    "USDCAD": 10.0,
    "USDCHF": 10.0,
    "USDCNH": 10.0,
    "USDHKD": 10.0,
    "USDINR": 10.0,
    "USDJPY": 10.0,
    "USDMXN": 10.0,
    "USDNOK": 10.0,
    "USDRUB": 10.0,
    "USDSEK": 10.0,
    "USDTHB": 10.0,
    "USDTRY": 10.0,
    "USDVND": 10.0,
    "USDZAR": 10.0,
    "ZARJPY": 10.0,
}


def calculate_position_size(
        equity: float,
        risk_percent: float,
        entry_price: float,
        stop_loss_price: float,
        instrument: str
) -> dict:
    """
    根据风险比率和止损距离计算交易仓位。

    Args:
        equity (float): 账户净值。
        risk_percent (float): 单笔风险比率（例如 0.02）。
        entry_price (float): 进场价格。
        stop_loss_price (float): 止损价格。
        instrument (str): 交易品种代码。

    Returns:
        dict: 包含仓位和风险金额的结果，或警告信息。
    """
    # 检查品种是否支持
    value_per_point = INSTRUMENTS_VALUE_PER_POINT.get(instrument)
    if value_per_point is None:
        return {"error": f"品种 '{instrument}' 的每点价值未定义，请检查品种名称。"}

    # 计算本次最大亏损金额
    risk_amount = equity * risk_percent

    # 计算你的账户能承受的最大止损距离（以点为单位）
    # 这里我们使用一个最小仓位（0.01手）来反推，因为实际交易不能小于这个值
    min_lot_size = 0.01
    max_tolerable_stop_loss_distance = risk_amount / (min_lot_size * value_per_point)

    # 获取大模型给出的信号止损距离
    signal_stop_loss_distance = abs(entry_price - stop_loss_price)

    # 核心逻辑：比较两个距离
    if signal_stop_loss_distance == 0:
        return {"error": "止损距离为0，无法计算仓位。"}

    if signal_stop_loss_distance > max_tolerable_stop_loss_distance:
        return {"warning": "温馨提醒：本次分析具备机会。但是您所设置的仓位参数不满足此次机会，注意仓位参数设置"}

    # 如果距离匹配，进行正常的仓位计算
    position_size = risk_amount / (signal_stop_loss_distance * value_per_point)

    return {
        "position_size_lots": round(position_size, 2),
        "risk_amount": round(risk_amount, 2)
    }


"""
以下为示例代码，仅在直接运行本文件时执行；被其他模块导入时不会产生任何输出。
"""

if __name__ == "__main__":
    # 假设用户账户信息
    user_account = {
        "equity": 5000.0,
        "risk_per_trade_percent": 0.02  # 2% 风险
    }

    # 示例 1: 止损距离合理的情况
    # 大模型给出的黄金交易信号，止损距离为 5 点 (2320.50 - 2315.50)
    trade_signal_ok = {
        "instrument": "XAUUSD",
        "entry_price": 2320.50,
        "stop_loss_price": 2315.50
    }

    print("--- 示例 1: 止损距离合理 ---")
    result_ok = calculate_position_size(
        equity=user_account["equity"],
        risk_percent=user_account["risk_per_trade_percent"],
        entry_price=trade_signal_ok["entry_price"],
        stop_loss_price=trade_signal_ok["stop_loss_price"],
        instrument=trade_signal_ok["instrument"]
    )
    print(f"调用参数: {trade_signal_ok}")
    print(f"返回结果: {result_ok}")
    # 预期输出: {'position_size_lots': 0.1, 'risk_amount': 100.0}
    print("-" * 30)

    # 示例 2: 止损距离过大，超出风险承受范围的情况
    # 大模型给出的另一个黄金信号，止损距离为 15 点 (2320.50 - 2305.50)
    trade_signal_warn = {
        "instrument": "XAUUSD",
        "entry_price": 2320.50,
        "stop_loss_price": 2305.50
    }

    print("--- 示例 2: 止损距离过大，超出风险承受范围 ---")
    result_warn = calculate_position_size(
        equity=user_account["equity"],
        risk_percent=user_account["risk_per_trade_percent"],
        entry_price=trade_signal_warn["entry_price"],
        stop_loss_price=trade_signal_warn["stop_loss_price"],
        instrument=trade_signal_warn["instrument"]
    )
    print(f"调用参数: {trade_signal_warn}")
    print(f"返回结果: {result_warn}")
    # 预期输出: {'warning': '温馨提醒：本次分析具备机会。但是您所设置的仓位参数不满足此次机会，注意仓位参数设置'}
    print("-" * 30)

    # 示例 3: 止损距离为0
    trade_signal_zero_sl = {
        "instrument": "XAUUSD",
        "entry_price": 2320.50,
        "stop_loss_price": 2320.50
    }

    print("--- 示例 3: 止损距离为0 ---")
    result_zero = calculate_position_size(
        equity=user_account["equity"],
        risk_percent=user_account["risk_per_trade_percent"],
        entry_price=trade_signal_zero_sl["entry_price"],
        stop_loss_price=trade_signal_zero_sl["stop_loss_price"],
        instrument=trade_signal_zero_sl["instrument"]
    )
    print(f"调用参数: {trade_signal_zero_sl}")
    print(f"返回结果: {result_zero}")
    # 预期输出: {'error': '止损距离为0，无法计算仓位。'}
    print("-" * 30)

