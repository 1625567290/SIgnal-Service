# main.py (V21 - Final Version)

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict

from kline_signal_detector import scan_signals
from supertrend import classify_latest_supertrend_tradingview as classify_latest_supertrend
from risk_calculator import calculate_position_size
from precision_utils import smart_round_by_type, format_number
from pydantic import BaseModel
from typing import List
import sys
import os
import importlib.util

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"],
                   allow_headers=["*"])


@app.get("/api/health")
def health_check():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


def calculate_risk_module(
        account_equity: float, risk_ratio: float,
        signal_info: dict, instrument_properties: dict
) -> dict:
    """
    统一使用 risk_calculator.calculate_position_size 来计算仓位，
    并把返回信息格式化为前端/报告使用的字段。
    """
    entry_price = signal_info.get("signal_close_price")
    stop_loss_price = signal_info.get("stop_loss")
    instrument_name = instrument_properties.get("name", "UNKNOWN")

    if entry_price is None or stop_loss_price is None:
        return {"error": "信号信息缺少价格"}

    # 调用独立仓位计算函数
    try:
        result = calculate_position_size(
            equity=account_equity,
            risk_percent=risk_ratio,
            entry_price=entry_price,
            stop_loss_price=stop_loss_price,
            instrument=instrument_name
        )
    except Exception as e:
        return {"error": f"仓位计算出错: {e}"}

    # 直接透出 error / warning
    if "error" in result:
        return {"error": result["error"]}
    if "warning" in result:
        return {
            "warning": result.get("warning"),
            "position_size_lots": result.get("position_size_lots", 0),
            "risk_per_trade_currency": smart_round_by_type(result.get("risk_amount", account_equity * risk_ratio), 'currency', [account_equity]),
            "entry_price": smart_round_by_type(entry_price, 'price', [entry_price, stop_loss_price]),
            "stop_loss_price": smart_round_by_type(stop_loss_price, 'price', [entry_price, stop_loss_price]),
            "take_profit_price": None
        }

    # === 关键：计算多档“进攻目标”（1R/1.5R/2R） ===
    stop_loss_distance_points = abs(entry_price - stop_loss_price)
    is_long = any(kw in str(signal_info.get('signal_type', '')) for kw in ["底分型", "看涨", "上破"])

    if is_long:
        tp_rr1  = entry_price + stop_loss_distance_points * 1.0
        tp_rr15 = entry_price + stop_loss_distance_points * 1.5
        tp_rr2  = entry_price + stop_loss_distance_points * 2.0
    else:
        tp_rr1  = entry_price - stop_loss_distance_points * 1.0
        tp_rr15 = entry_price - stop_loss_distance_points * 1.5
        tp_rr2  = entry_price - stop_loss_distance_points * 2.0

    return {
        "position_size_lots": result.get("position_size_lots"),
        "entry_price": smart_round_by_type(entry_price, 'price', [entry_price, stop_loss_price]),
        "stop_loss_price": smart_round_by_type(stop_loss_price, 'price', [entry_price, stop_loss_price]),
        # 保留原1R字段（兼容旧前端）
        "take_profit_price": smart_round_by_type(tp_rr1, 'price', [entry_price, stop_loss_price]),
        "risk_per_trade_currency": smart_round_by_type(result.get("risk_amount", account_equity * risk_ratio), 'currency', [account_equity]),
        # 新增：进攻目标
        "attack_targets": {
            "rr1": smart_round_by_type(tp_rr1, 'price', [entry_price, stop_loss_price]),
            "rr1_5": smart_round_by_type(tp_rr15, 'price', [entry_price, stop_loss_price]),
            "rr2": smart_round_by_type(tp_rr2, 'price', [entry_price, stop_loss_price])
        }
    }



def _format_signals_sequentially(signals: list) -> list:
    """为同类型的信号添加序号 (e.g., "顶分型1", "顶分型2")。"""
    counts = defaultdict(int)
    formatted_signals = []
    for signal in signals:
        base_type = signal['signal_type']
        counts[base_type] += 1
        signal['signal_type'] = f"{base_type}{counts[base_type]}"
        formatted_signals.append(signal)
    return formatted_signals





class KlineData(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: int

class AnalysisRequest(BaseModel):
    kline_data: List[KlineData]
    account_equity: float = 100000.0
    risk_ratio: float = 0.05
    instrument_name: str = "默认品种"
    value_per_point: float = 10.0

@app.post("/api/kline-analysis")
def post_kline_analysis(request: AnalysisRequest):
    # 使用传入的参数
    user_inputs = {"account_equity": request.account_equity, "risk_ratio": request.risk_ratio}
    instrument_properties = {"name": request.instrument_name, "value_per_point": request.value_per_point}

    # 将传入的K线数据转换为DataFrame
    kline_data_list = []
    for kline in request.kline_data:
        kline_data_list.append({
            'timestamp': pd.to_datetime(kline.timestamp),
            'open': kline.open,
            'high': kline.high,
            'low': kline.low,
            'close': kline.close,
            'volume': kline.volume
        })
    
    kline_df = pd.DataFrame(kline_data_list)
    kline_df.set_index('timestamp', inplace=True)
    
    # 使用真实数据进行信号分析
    signals = scan_signals(kline_df)
    signals = _format_signals_sequentially(signals)

    signals_with_risk_module = []
    for signal in signals:
        risk_module = calculate_risk_module(
            account_equity=user_inputs["account_equity"],
            risk_ratio=user_inputs["risk_ratio"],
            signal_info=signal,
            instrument_properties=instrument_properties
        )
        signal['risk_module'] = risk_module

        # FIX 4: 在终端输出最大可亏损金额
        if "error" not in risk_module:
            risk_pct = smart_round_by_type(user_inputs['risk_ratio'] * 100, 'percentage', [user_inputs['account_equity']])
            print(f"信号 {signal['signal_type']}: 账户资金 ${format_number(user_inputs['account_equity'])}, "
                  f"风险比例 {risk_pct:.2f}%, "
                  f"最大可亏损金额为 ${format_number(risk_module['risk_per_trade_currency'])}")

        signals_with_risk_module.append(signal)

    analysis_report_md = f"""
### **TTPS 交易分析报告**
**报告时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
---
"""
    if not signals_with_risk_module:
        analysis_report_md += "#### **侦测到的交易信号**\n* 未发现明确的交易信号。*\n"
    else:
        for signal in signals_with_risk_module:
            risk_info = signal['risk_module']
            analysis_report_md += f"#### **信号: {signal['signal_type']} @ {signal['time']}**\n"

            if "error" in risk_info:
                analysis_report_md += f"* **入场计划**: **不可执行**\n* **原因**: {risk_info['error']}\n---"
                continue

            # 兼容无评分/空评分的信号（如某些分型）：显示为 N/A，避免格式化异常
            _score_val = signal.get('score')
            _score_text = format_number(_score_val) if isinstance(_score_val, (int, float)) else "N/A"

            # 对风险/价格等数值使用安全格式化，避免 None 触发格式化错误
            _fmt2 = lambda x: format_number(x) if isinstance(x, (int, float)) else "N/A"
            entry_txt = _fmt2(risk_info.get('entry_price'))
            stop_txt = _fmt2(risk_info.get('stop_loss_price'))
            tp_txt = _fmt2(risk_info.get('take_profit_price'))  # 可能为 None（例如 warning 分支）
            risk_amt_txt = _fmt2(risk_info.get('risk_per_trade_currency'))
            lots_val = risk_info.get('position_size_lots')
            lots_txt = f"{lots_val}" if (lots_val is not None) else "N/A"

            # 判定多空方向：用于“观察条件”文案
            is_long = any(kw in str(signal.get('signal_type', '')) for kw in ["底分型", "看涨", "上破"])
            observe_txt = "有效突破，存在多头机会" if is_long else "有效跌破，存在空头机会"

            # 进攻目标（1R/1.5R/2R）
            atk = risk_info.get('attack_targets', {})
            tp_rr1  = _fmt2(atk.get('rr1'))
            tp_rr15 = _fmt2(atk.get('rr1_5'))
            tp_rr2  = _fmt2(atk.get('rr2'))
          
            analysis_report_md += f"""
* **综合判断**: 信号评分 {_score_text}/10.0，构成潜在交易机会。
* **信号维度**: 在 {signal['time']} 于价格 {entry_txt} 附近出现 **{signal['signal_type']}**。

---
##### **交易计划**
* **最大可亏损金额**: 根据您的设置，本笔交易的最大风险金额为 **${risk_amt_txt}**。
* **观察条件**: {observe_txt}
* **仓位计算**: 基于最大风险金额，建议仓位为 **{lots_txt}** 手。
* **防守参考**: 设置在信号K线极值点 (价格: **{stop_txt}** )。
* **进攻目标**: 目标1(1倍盈亏比): **{tp_rr1}**；目标2(1.5倍盈亏比): **{tp_rr15}**；目标3(2倍盈亏比): **{tp_rr2}**。
"""  # FIX 1: 移除了此处的标准操作提醒

    kline_data_for_frontend = kline_df.reset_index().to_dict('records')
    for item in kline_data_for_frontend:
        item['time'] = item.pop('timestamp').timestamp()

    return {"kline_data": kline_data_for_frontend, "signals": signals_with_risk_module,
            "analysis_report": analysis_report_md}




# ==================== 以损定仓独立接口 ====================

class RiskPositionRequest(BaseModel):
    equity: float
    risk_percent: float
    entry_price: float
    stop_loss_price: float
    instrument: str


@app.post("/api/risk-position")
def post_risk_position(request: RiskPositionRequest):
    """以损定仓：根据账户资金、风险比例和止损距离计算建议手数等（与前端示例字段保持一致）。"""
    result = calculate_position_size(
        equity=request.equity,
        risk_percent=request.risk_percent,
        entry_price=request.entry_price,
        stop_loss_price=request.stop_loss_price,
        instrument=request.instrument
    )
    return result


# ==================== 超级趋势(替换原趋势雷达) ====================

class SupertrendRequest(BaseModel):
    kline_data: List[KlineData]
    atr_period: int = 20
    multiplier: float = 5.0
    use_sma: bool = False


@app.post("/api/trend-radar")
def post_trend_radar(request: SupertrendRequest):
    """超级趋势分析API（已替换原TLR趋势雷达）。输入 H/L/C，输出 Bullish 或 Bearish。"""
    # 将传入的K线数据转换为DataFrame
    kline_data_list = []
    for kline in request.kline_data:
        kline_data_list.append({
            'timestamp': pd.to_datetime(kline.timestamp),
            'open': kline.open,
            'high': kline.high,
            'low': kline.low,
            'close': kline.close,
            'volume': kline.volume
        })

    kline_df = pd.DataFrame(kline_data_list)
    kline_df.set_index('timestamp', inplace=True)
    if len(kline_df) < request.atr_period + 1:
        return {"error": f"数据量不足，至少需要 {request.atr_period + 1} 根K线以计算ATR"}

    result = classify_latest_supertrend(
        kline_df,
        atr_period=request.atr_period,
        multiplier=request.multiplier,
        use_sma=request.use_sma
    )

    if 'error' in result:
        return result

    cn_map = {"Bullish": "多头趋势", "Bearish": "空头趋势"}
    analysis = f"""
### **超级趋势分析报告**
**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**参数**: ATR周期={request.atr_period}, 乘数={request.multiplier}

#### **趋势判断结果**
- **综合判断**: {cn_map.get(result['trend_label'], result['trend_label'])}
- **最新收盘价**: {format_number(result['latest_close'])}
- **上轨/下轨**: {result['upper_band']} / {result['lower_band']}
"""

    return {
        "trend_label": result['trend_label'],
        "trend_label_cn": cn_map.get(result['trend_label'], result['trend_label_cn']),
        "upper_band": result['upper_band'],
        "lower_band": result['lower_band'],
        "latest_close": result['latest_close'],
        "atr_period": request.atr_period,
        "multiplier": request.multiplier,
        "analysis_report": analysis,
        "timestamp": datetime.now().isoformat()
    }


# ==================== 支撑阻力位分析模块 ====================

def calculate_support_resistance(df: pd.DataFrame, bb_period: int = 60) -> dict:
    """计算支撑阻力位"""
    if len(df) < bb_period:
        return {"error": f"数据量不足，需要至少{bb_period}根K线"}
    
    # 计算布林带
    close = df['close']
    bb_mean = close.rolling(window=bb_period).mean()
    bb_std = close.rolling(window=bb_period).std()
    upper_band = bb_mean + (bb_std * 2)
    lower_band = bb_mean - (bb_std * 2)
    
    # 寻找局部极值点
    high_vals = df['high'].values
    low_vals = df['low'].values
    
    resistance_levels = []
    support_levels = []
    
    # 检测高点（阻力位）
    for i in range(5, len(high_vals) - 5):
        if (high_vals[i] > high_vals[i-1] and high_vals[i] > high_vals[i+1] and
            high_vals[i] > high_vals[i-2] and high_vals[i] > high_vals[i+2]):
            resistance_levels.append(high_vals[i])
    
    # 检测低点（支撑位）
    for i in range(5, len(low_vals) - 5):
        if (low_vals[i] < low_vals[i-1] and low_vals[i] < low_vals[i+1] and
            low_vals[i] < low_vals[i-2] and low_vals[i] < low_vals[i+2]):
            support_levels.append(low_vals[i])
    
    # 添加布林带作为动态支撑阻力
    if not pd.isna(upper_band.iloc[-1]):
        resistance_levels.append(upper_band.iloc[-1])
    if not pd.isna(lower_band.iloc[-1]):
        support_levels.append(lower_band.iloc[-1])
    
    # 合并相近的水平位（阈值5个点）
    def merge_levels(levels, threshold=5):
        if not levels:
            return []
        levels = sorted(levels)
        merged = []
        i = 0
        while i < len(levels):
            group = [levels[i]]
            j = i + 1
            while j < len(levels) and abs(levels[j] - levels[i]) < threshold:
                group.append(levels[j])
                j += 1
            merged.append(np.mean(group))
            i = j
        return merged
    
    resistance_levels = merge_levels(resistance_levels)
    support_levels = merge_levels(support_levels)
    
    # 筛选有效的支撑阻力位
    current_price = close.iloc[-1]
    valid_resistance = sorted([r for r in resistance_levels if r > current_price])[:3]
    valid_support = sorted([s for s in support_levels if s < current_price], reverse=True)[:3]
    
    return {
        "current_price": smart_round_by_type(current_price, 'price', [current_price]),
        "resistance_levels": [smart_round_by_type(r, 'price', [current_price]) for r in valid_resistance],
        "support_levels": [smart_round_by_type(s, 'price', [current_price]) for s in valid_support],
        "bollinger_upper": smart_round_by_type(upper_band.iloc[-1], 'price', [current_price]) if not pd.isna(upper_band.iloc[-1]) else None,
        "bollinger_lower": smart_round_by_type(lower_band.iloc[-1], 'price', [current_price]) if not pd.isna(lower_band.iloc[-1]) else None,
        "bollinger_middle": smart_round_by_type(bb_mean.iloc[-1], 'price', [current_price]) if not pd.isna(bb_mean.iloc[-1]) else None
    }


class SupportResistanceRequest(BaseModel):
    kline_data: List[KlineData]
    bb_period: int = 60

@app.post("/api/support-resistance")  
def post_support_resistance(request: SupportResistanceRequest):
    """支撑阻力位分析API"""
    try:
        # 将传入的K线数据转换为DataFrame
        kline_data_list = []
        for kline in request.kline_data:
            kline_data_list.append({
                'timestamp': pd.to_datetime(kline.timestamp),
                'open': kline.open,
                'high': kline.high,
                'low': kline.low,
                'close': kline.close,
                'volume': kline.volume
            })
        
        kline_df = pd.DataFrame(kline_data_list)
        kline_df.set_index('timestamp', inplace=True)
        
        result = calculate_support_resistance(kline_df, bb_period=request.bb_period)

        # === 新增: 基于 ATR(5) 的“新高阻力位”计算 ===
        def _atr(series_df: pd.DataFrame, period: int) -> pd.Series:
            high_low = series_df['high'] - series_df['low']
            high_prev_close = (series_df['high'] - series_df['close'].shift(1)).abs()
            low_prev_close = (series_df['low'] - series_df['close'].shift(1)).abs()
            tr = pd.concat([high_low, high_prev_close, low_prev_close], axis=1).max(axis=1)
            return tr.ewm(span=period, adjust=False).mean()

        if len(kline_df) >= 6:  # 至少 5+1 根
            atr5 = _atr(kline_df, period=5)
            last_atr5 = float(atr5.iloc[-1]) if not pd.isna(atr5.iloc[-1]) else None
            y_close = float(kline_df['close'].iloc[-2])
            if last_atr5 is not None:
                res1 = y_close + 0.5 * last_atr5
                res2 = y_close + 0.886 * last_atr5
                result["new_high_resistance_from_yesterday_close"] = {
                    "atr_period": 5,
                    "yesterday_close": smart_round_by_type(y_close, 'price', [y_close]),
                    "atr": smart_round_by_type(last_atr5, 'price', [y_close]),
                    "resistance_level_1": smart_round_by_type(res1, 'price', [y_close]),
                    "resistance_level_2": smart_round_by_type(res2, 'price', [y_close])
                }
            else:
                result["new_high_resistance_from_yesterday_close"] = {"error": "ATR(5) 计算为 NaN"}
        else:
            result["new_high_resistance_from_yesterday_close"] = {"error": "数据不足，至少需要 6 根K线"}
        
        if "error" in result:
            return result
    except Exception as e:
        return {"error": f"计算支撑阻力位时发生错误: {str(e)}"}
    
    # 生成分析报告
    sr_report = f"""
### **支撑阻力位分析报告**
**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**当前价格**: ${result['current_price']}

#### **关键阻力位**
"""
    
    for i, resistance in enumerate(result['resistance_levels'], 1):
        distance = ((resistance - result['current_price']) / result['current_price']) * 100
        # 使用精度控制的涨跌幅
        distance_rounded = smart_round_by_type(distance, 'percentage', [result['current_price']])
        sr_report += f"- **阻力位{i}**: ${resistance} (距离当前价格 +{distance_rounded:.2f}%)\n"
    
    sr_report += "\n#### **关键支撑位**\n"
    
    for i, support in enumerate(result['support_levels'], 1):
        distance = ((result['current_price'] - support) / result['current_price']) * 100
        # 使用精度控制的涨跌幅
        distance_rounded = smart_round_by_type(distance, 'percentage', [result['current_price']])
        sr_report += f"- **支撑位{i}**: ${support} (距离当前价格 -{distance_rounded:.2f}%)\n"
    
    # 新增：展示基于 ATR(5) 的新高阻力位
    nh = result.get("new_high_resistance_from_yesterday_close", {})
    sr_report += "\n#### **基于ATR(5)的新高阻力位**\n"
    if "error" in nh:
        sr_report += f"- {nh['error']}\n"
    else:
        sr_report += (
            f"- **昨日收盘**: ${nh['yesterday_close']}\n"
            f"- **ATR(5)**: {nh['atr']}\n"
            f"- **阻力位1 (收盘+0.5*ATR)**: ${nh['resistance_level_1']}\n"
            f"- **阻力位2 (收盘+0.886*ATR)**: ${nh['resistance_level_2']}\n"
        )

    sr_report += f"""
#### **布林带指标**
- **上轨**: ${result['bollinger_upper']}
- **中轨**: ${result['bollinger_middle']} 
- **下轨**: ${result['bollinger_lower']}

#### **交易策略建议**
- **突破交易**: 关注价格突破关键阻力位的确认信号
- **反弹交易**: 在支撑位附近寻找反弹机会
- **区间交易**: 在支撑阻力区间内进行高抛低吸
"""
    
    result["analysis_report"] = sr_report
    result["timestamp"] = datetime.now().isoformat()
    
    return result


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
