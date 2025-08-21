# main.py (V21 - Final Version)

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict

from kline_signal_detector import scan_signals
from risk_calculator import calculate_position_size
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
    计算以损定仓的风险模块, 已新增最大亏损检查。
    """
    entry_price = signal_info.get("signal_close_price")
    stop_loss_price = signal_info.get("stop_loss")
    if entry_price is None or stop_loss_price is None:
        return {"error": "信号信息缺少价格"}

    stop_loss_distance_points = abs(entry_price - stop_loss_price)
    if stop_loss_distance_points == 0:
        return {"error": "止损距离为0"}

    max_risk_amount_currency = account_equity * risk_ratio
    value_per_point = instrument_properties.get("value_per_point", 1.0)

    trade_risk_per_unit = stop_loss_distance_points * value_per_point
    if trade_risk_per_unit > max_risk_amount_currency:
        return {
            "error": f"交易单手所需风险 ${trade_risk_per_unit:.2f}，已超过您预设的最大可亏损金额 ${max_risk_amount_currency:.2f}。"}

    position_size = max_risk_amount_currency / trade_risk_per_unit

    if "底分型" in signal_info['signal_type'] or "上破" in signal_info['signal_type']:
        take_profit_price = entry_price + stop_loss_distance_points
    else:
        take_profit_price = entry_price - stop_loss_distance_points

    return {
        "position_size_lots": round(position_size, 2),
        "entry_price": round(entry_price, 4),
        "stop_loss_price": round(stop_loss_price, 4),
        "take_profit_price": round(take_profit_price, 4),
        "risk_per_trade_currency": round(max_risk_amount_currency, 2)  # 将最大风险金额也返回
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
            print(f"信号 {signal['signal_type']}: 账户资金 ${user_inputs['account_equity']:.2f}, "
                  f"风险比例 {user_inputs['risk_ratio'] * 100}%, "
                  f"最大可亏损金额为 ${risk_module['risk_per_trade_currency']:.2f}")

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

            analysis_report_md += f"""
* **综合判断**: 信号评分 {signal['score']:.1f}/10.0，构成潜在交易机会。
* **信号维度**: 在 {signal['time']} 于价格 {risk_info['entry_price']:.2f} 附近出现 **{signal['signal_type']}**。

---
##### **入场计划**
* **最大可亏损金额**: 根据您的设置，本笔交易的最大风险金额为 **${risk_info['risk_per_trade_currency']:.2f}**。
* **入场条件**: 在信号K线收盘价 **{risk_info['entry_price']:.2f}** 附近入场。
* **仓位计算**: 基于最大风险金额，建议仓位为 **{risk_info['position_size_lots']}** 手。
* **止损设置**: 设置在信号K线极值点 (价格: **{risk_info['stop_loss_price']:.2f}**)。
* **止盈设置**: 初步目标设在1:1盈亏比位置 (价格: **{risk_info['take_profit_price']:.2f}**)。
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


# ==================== 趋势雷达分析模块 ====================

def extract_window_features(prices: np.ndarray) -> dict:
    """提取窗口特征用于趋势分类"""
    y = np.asarray(prices).astype(float)
    n = len(y)
    
    # 线性拟合
    if n < 2:
        return {"slope": 0.0, "r2": 0.0, "net_ret": 0.0, "zero_crossings": 0, "volatility_ratio": 1e9}
    
    x = np.arange(n).astype(float)
    a, b = np.polyfit(x, y, 1)
    yhat = a * x + b
    ss_res = np.sum((y - yhat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else 0.0
    resid_std = float(np.sqrt(ss_res / max(1, n - 2)))
    
    # 其他特征
    mean_p = float(np.mean(y)) if len(y) > 0 else 0.0
    net_ret = float((y[-1] - y[0]) / mean_p) if mean_p != 0 else 0.0
    slope_norm = float(a / mean_p) if mean_p != 0 else 0.0
    
    # 穿零次数
    detrended = y - yhat
    s = np.sign(detrended)
    for i in range(1, len(s)):
        if s[i] == 0:
            s[i] = s[i-1]
    zero_crossings = int(np.sum(s[1:] * s[:-1] < 0))
    
    volatility_ratio = float(resid_std / (abs(a) * n) if (abs(a) * n) > 1e-12 else 1e9)
    
    return {
        "slope": float(a),
        "slope_norm": slope_norm,
        "r2": float(r2),
        "net_ret": net_ret,
        "zero_crossings": zero_crossings,
        "volatility_ratio": volatility_ratio,
        "mean_price": mean_p
    }


def classify_trend(features: dict) -> str:
    """基于特征进行趋势分类"""
    r2 = features['r2']
    slope_norm = features['slope_norm']
    net = features['net_ret']
    zc = features['zero_crossings']
    volr = features['volatility_ratio']
    
    # 强振荡检测
    if (zc >= 5) or (volr >= 2.0):
        if net >= 0.01:
            return 'osc_up'
        elif net <= -0.01:
            return 'osc_down'
        else:
            return 'osc_neutral'
    
    # 趋势检测
    if (r2 >= 0.65) and (abs(slope_norm) >= 0.0015):
        return 'bullish' if slope_norm > 0 else 'bearish'
    
    # 弱方向振荡
    if net >= 0.004:
        return 'osc_up'
    if net <= -0.004:
        return 'osc_down'
    return 'osc_neutral'


class TrendRadarRequest(BaseModel):
    kline_data: List[KlineData]
    window_size: int = 30

@app.post("/api/trend-radar")
def post_trend_radar(request: TrendRadarRequest):
    """趋势雷达分析API"""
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
    close_prices = kline_df['close'].values
    
    # 分析最近N根K线
    window_size = request.window_size
    if len(close_prices) < window_size:
        return {"error": f"数据量不足，需要至少{window_size}根K线"}
    
    recent_prices = close_prices[-window_size:]
    features = extract_window_features(recent_prices)
    trend_label = classify_trend(features)
    
    # 中文标签映射
    label_mapping = {
        'bullish': '明确看多',
        'bearish': '明确看空', 
        'osc_up': '振荡看多',
        'osc_down': '振荡看空',
        'osc_neutral': '振荡中性'
    }
    
    # 生成分析报告
    trend_report = f"""
### **趋势雷达分析报告**
**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**分析周期**: 最近{window_size}根K线

#### **趋势判断结果**
- **综合判断**: {label_mapping.get(trend_label, trend_label)}
- **置信度评分**: {features['r2']*10:.1f}/10.0

#### **技术指标详情**
- **线性斜率**: {features['slope']:.6f}
- **归一化斜率**: {features['slope_norm']:.6f}
- **拟合度(R²)**: {features['r2']:.4f}
- **净收益率**: {features['net_ret']:.2%}
- **振荡强度**: {features['zero_crossings']}次穿零
- **波动比率**: {features['volatility_ratio']:.2f}

#### **交易建议**
"""
    
    if trend_label == 'bullish':
        trend_report += "- **建议**: 考虑做多机会，关注回调买入点\n- **风险**: 注意突破失败的反转风险"
    elif trend_label == 'bearish':
        trend_report += "- **建议**: 考虑做空机会，关注反弹卖出点\n- **风险**: 注意突破失败的反转风险"
    elif trend_label == 'osc_up':
        trend_report += "- **建议**: 震荡上行，可逢低买入\n- **风险**: 注意震荡区间突破"
    elif trend_label == 'osc_down':
        trend_report += "- **建议**: 震荡下行，可逢高卖出\n- **风险**: 注意震荡区间突破"
    else:
        trend_report += "- **建议**: 趋势不明，观望为主\n- **风险**: 等待明确信号再入场"
    
    return {
        "trend_label": trend_label,
        "trend_label_cn": label_mapping.get(trend_label, trend_label),
        "confidence_score": round(features['r2'] * 10, 1),
        "features": features,
        "analysis_report": trend_report,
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
        "current_price": round(current_price, 2),
        "resistance_levels": [round(r, 2) for r in valid_resistance],
        "support_levels": [round(s, 2) for s in valid_support],
        "bollinger_upper": round(upper_band.iloc[-1], 2) if not pd.isna(upper_band.iloc[-1]) else None,
        "bollinger_lower": round(lower_band.iloc[-1], 2) if not pd.isna(lower_band.iloc[-1]) else None,
        "bollinger_middle": round(bb_mean.iloc[-1], 2) if not pd.isna(bb_mean.iloc[-1]) else None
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
        sr_report += f"- **阻力位{i}**: ${resistance} (距离当前价格 +{distance:.1f}%)\n"
    
    sr_report += "\n#### **关键支撑位**\n"
    
    for i, support in enumerate(result['support_levels'], 1):
        distance = ((result['current_price'] - support) / result['current_price']) * 100
        sr_report += f"- **支撑位{i}**: ${support} (距离当前价格 -{distance:.1f}%)\n"
    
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