# risk_calculator_api.py

import math

# ========================
# 品种合约规模与精度
# ========================
INSTRUMENTS_SPEC = {
    # 加密 / 贵金属 / 指数 / 能源
    "BTCXAU": {"contract_size": 1, "precision": 2},
    "COPPER": {"contract_size": 25000, "precision": 4},   # 1手=25000磅，点=0.0001
    "ETHXAU": {"contract_size": 1, "precision": 2},
    "NAS100XAU": {"contract_size": 1, "precision": 1},
    "NGAS": {"contract_size": 10000, "precision": 3},
    "SPX500XAU": {"contract_size": 1, "precision": 1},
    "UKOIL": {"contract_size": 1000, "precision": 2},
    "USOIL": {"contract_size": 1000, "precision": 2},
    "XAGUSD": {"contract_size": 5000, "precision": 3},    # 银
    "XAUAUD": {"contract_size": 100, "precision": 2},
    "XAUBRT": {"contract_size": 100, "precision": 2},
    "XAUCHF": {"contract_size": 100, "precision": 2},
    "XAUCNH": {"contract_size": 100, "precision": 2},
    "XAUCOP": {"contract_size": 100, "precision": 2},
    "XAUEUR": {"contract_size": 100, "precision": 2},
    "XAUGBP": {"contract_size": 100, "precision": 2},
    "XAUHKD": {"contract_size": 100, "precision": 2},
    "XAUJPY": {"contract_size": 100, "precision": 0},     # 黄金日元报价整数
    "XAUSGD": {"contract_size": 100, "precision": 2},
    "XAUUSD": {"contract_size": 100, "precision": 2},     # 黄金
    "XAUWTI": {"contract_size": 100, "precision": 2},
    "XAUXAG": {"contract_size": 100, "precision": 2},
    "XAUXPD": {"contract_size": 100, "precision": 2},
    "XAUXPT": {"contract_size": 100, "precision": 2},
    "XPDUSD": {"contract_size": 100, "precision": 2},
    "XPTUSD": {"contract_size": 100, "precision": 2},

    # 外汇主要货币对
    "AUDCAD": {"contract_size": 100000, "precision": 5},
    "AUDCHF": {"contract_size": 100000, "precision": 5},
    "AUDJPY": {"contract_size": 100000, "precision": 3},
    "AUDNZD": {"contract_size": 100000, "precision": 5},
    "AUDUSD": {"contract_size": 100000, "precision": 5},
    "CADCHF": {"contract_size": 100000, "precision": 5},
    "CADJPY": {"contract_size": 100000, "precision": 3},
    "CHFJPY": {"contract_size": 100000, "precision": 3},
    "DXY": {"contract_size": 1000, "precision": 2},
    "EURAUD": {"contract_size": 100000, "precision": 5},
    "EURCAD": {"contract_size": 100000, "precision": 5},
    "EURCHF": {"contract_size": 100000, "precision": 5},
    "EURGBP": {"contract_size": 100000, "precision": 5},
    "EURJPY": {"contract_size": 100000, "precision": 3},
    "EURNOK": {"contract_size": 100000, "precision": 5},
    "EURNZD": {"contract_size": 100000, "precision": 5},
    "EURSEK": {"contract_size": 100000, "precision": 5},
    "EURTRY": {"contract_size": 100000, "precision": 5},
    "EURUSD": {"contract_size": 100000, "precision": 5},
    "GBPAUD": {"contract_size": 100000, "precision": 5},
    "GBPCAD": {"contract_size": 100000, "precision": 5},
    "GBPCHF": {"contract_size": 100000, "precision": 5},
    "GBPJPY": {"contract_size": 100000, "precision": 3},
    "GBPNZD": {"contract_size": 100000, "precision": 5},
    "GBPUSD": {"contract_size": 100000, "precision": 5},
    "NZDCAD": {"contract_size": 100000, "precision": 5},
    "NZDCHF": {"contract_size": 100000, "precision": 5},
    "NZDJPY": {"contract_size": 100000, "precision": 3},
    "NZDUSD": {"contract_size": 100000, "precision": 5},
    "TRYJPY": {"contract_size": 100000, "precision": 3},
    "USDARS": {"contract_size": 100000, "precision": 5},
    "USDBRL": {"contract_size": 100000, "precision": 5},
    "USDCAD": {"contract_size": 100000, "precision": 5},
    "USDCHF": {"contract_size": 100000, "precision": 5},
    "USDCNH": {"contract_size": 100000, "precision": 5},
    "USDHKD": {"contract_size": 100000, "precision": 5},
    "USDINR": {"contract_size": 100000, "precision": 5},
    "USDJPY": {"contract_size": 100000, "precision": 3},
    "USDMXN": {"contract_size": 100000, "precision": 5},
    "USDNOK": {"contract_size": 100000, "precision": 5},
    "USDRUB": {"contract_size": 100000, "precision": 5},
    "USDSEK": {"contract_size": 100000, "precision": 5},
    "USDTHB": {"contract_size": 100000, "precision": 5},
    "USDTRY": {"contract_size": 100000, "precision": 5},
    "USDVND": {"contract_size": 100000, "precision": 5},
    "USDZAR": {"contract_size": 100000, "precision": 5},
    "ZARJPY": {"contract_size": 100000, "precision": 3},
}

# ========================
# 汇率字典（静态假设）
# ========================
FX_RATES = {
    "USD": 1.0,
    "EUR": 1.07,
    "JPY": 0.0067,
    "GBP": 1.25,
    "AUD": 0.65,
    "NZD": 0.59,
    "CAD": 0.73,
    "CHF": 1.12,
    "CNY": 0.14,
    "CNH": 0.14,
    "HKD": 0.13,
    "SGD": 0.74,
    "BRL": 0.20,
    "ZAR": 0.054,
    "TRY": 0.036,
    "NOK": 0.091,
    "SEK": 0.089,
    "MXN": 0.059,
    "INR": 0.012,
    "THB": 0.027,
    "VND": 0.000041,
    "RUB": 0.010,
    "ARS": 0.0011,
}

# ========================
# 工具方法
# ========================
def get_contract_spec(instrument: str):
    return INSTRUMENTS_SPEC.get(instrument, {"contract_size": 100000, "precision": 5})

def get_fx_rate(currency: str) -> float:
    return FX_RATES.get(currency, 1.0)

def parse_instrument_currency(instrument: str):
    """
    根据品种字符串推断报价货币。
    """
    if len(instrument) == 6:  # 标准外汇对
        return instrument[3:]
    elif instrument.startswith("XAU") or instrument.startswith("XAG") or instrument.startswith("XPT") or instrument.startswith("XPD"):
        return instrument[3:]
    else:
        return "USD"

# ========================
# 主函数：仓位计算
# ========================
def calculate_position_size(equity: float, risk_percent: float,
                            entry_price: float, stop_loss_price: float,
                            instrument: str):
    spec = get_contract_spec(instrument)
    contract_size = spec["contract_size"]
    precision = spec["precision"]

    stop_loss_pips = abs(entry_price - stop_loss_price)
    if stop_loss_pips == 0:
        return {"error": "止损距离为0，无法计算仓位。"}

    risk_amount = equity * risk_percent

    pip_value_quote = contract_size * (10 ** -precision)

    quote_currency = parse_instrument_currency(instrument)
    fx_rate = get_fx_rate(quote_currency)

    pip_value_account = pip_value_quote * fx_rate

    if stop_loss_pips * pip_value_account == 0:
        return {"error": "点值为0，无法计算仓位。"}

    position_size = risk_amount / (stop_loss_pips * pip_value_account)

    if position_size <= 0.01:  # 小于最小手数
        return {"warning": "温馨提醒：本次分析具备机会。但是您所设置的仓位参数不满足此次机会，注意仓位参数设置"}

    return {
        "position_size_lots": round(position_size, 2),
        "risk_amount": round(risk_amount, 2)
    }

# ========================
# 示例运行
# ========================
if __name__ == "__main__":
    # 假设用户账户信息
    user_account = {
        "equity": 5000.0,
        "risk_per_trade_percent": 0.02  # 2% 风险
    }

    # 示例 1: 止损距离合理的情况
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
    print("-" * 30)

    # 示例 2: 止损距离过大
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
    print("-" * 30)
