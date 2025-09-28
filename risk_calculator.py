# risk_calculator_api.py

import math
from precision_utils import smart_round_by_type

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
    """返回某品种的合约规格（contract_size, precision）。"""
    return INSTRUMENTS_SPEC.get(instrument, {"contract_size": 100000, "precision": 5})

def get_fx_rate(currency: str) -> float:
    return FX_RATES.get(currency, 1.0)

def parse_instrument_currency(instrument: str):
    """
    根据品种字符串推断报价货币（简化版）。
    例如 'EURUSD' -> 'USD'；'XAUUSD' -> 'USD'。
    """
    if len(instrument) == 6:  # 标准外汇对如 EURUSD
        return instrument[3:]
    elif instrument.startswith("XAU") or instrument.startswith("XAG") or instrument.startswith("XPT") or instrument.startswith("XPD"):
        return instrument[3:]
    else:
        return "USD"

def calculate_position_size(equity: float, risk_percent: float,
                            entry_price: float, stop_loss_price: float,
                            instrument: str):
    """
    按“以损定仓”计算建议手数（standard lots）。
    - equity: 账户权益（以账户货币计）
    - risk_percent: 单笔交易风险占比（例如 0.02 表示 2%）
    - entry_price, stop_loss_price: 价格（报价形式）
    - instrument: 品种代码（如 'EURUSD','XAUUSD'）
    返回：
    - 若正常，返回 { "position_size_lots": float, "risk_amount": float }
    - 若错误或不合理，返回包含 "error" 或 "warning" 的 dict
    """
    # 参数校验
    if entry_price is None or stop_loss_price is None:
        return {"error": "缺少 entry_price 或 stop_loss_price 参数。"}

    try:
        entry = float(entry_price)
        stop = float(stop_loss_price)
    except Exception as e:
        return {"error": f"价格参数无法解析为数字: {e}"}

    stop_loss_pips = abs(entry - stop)
    if stop_loss_pips == 0:
        return {"error": "止损距离为0，无法计算仓位。请检查止损/入场价格。"}

    spec = get_contract_spec(instrument)
    contract_size = spec["contract_size"]
    precision = spec.get("precision", 5)

    risk_amount = equity * risk_percent
    # 修正点：正确计算每手风险（以账户货币计）：
    # trade_risk_per_lot = contract_size * price_diff * fx_rate
    quote_currency = parse_instrument_currency(instrument)
    fx_rate = get_fx_rate(quote_currency)

    trade_risk_per_lot = contract_size * stop_loss_pips * fx_rate

    if trade_risk_per_lot == 0:
        return {"error": "每手风险计算为0，检查合约规格或价格精度设置。"}

    position_size = risk_amount / trade_risk_per_lot

    # 如果 position_size 非常小，返回 warning（与原逻辑兼容）
    if position_size <= 0.01:
        return {"warning": "温馨提醒：本次分析具备机会。但是您所设置的仓位参数不满足此次机会，注意仓位参数设置",
                "position_size_lots": smart_round_by_type(position_size, 'ratio', [entry, stop]),
                "risk_amount": smart_round_by_type(risk_amount, 'currency', [equity])}

    return {
        "position_size_lots": smart_round_by_type(position_size, 'ratio', [entry, stop]),
        "risk_amount": smart_round_by_type(risk_amount, 'currency', [equity])
    }

# ========================
# 示例运行（保留，用于本地调试）
# ========================
if __name__ == "__main__":
    user_account = {
        "equity": 5000.0,
        "risk_per_trade_percent": 0.02  # 2% 风险
    }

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

    trade_signal_zero_sl = {
        "instrument": "EURUSD",
        "entry_price": 1.1015,
        "stop_loss_price": 1.1015
    }
    print("--- 示例 2: 止损距离为0 ---")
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
