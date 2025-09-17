# kline_signal_detector.py (V20 - Simplified Naming)

import pandas as pd
import numpy as np
from typing import Optional

import pandas as pd
import numpy as np


def calculate_atr(kline_data: pd.DataFrame, period: int = 20) -> pd.Series:
    """
    计算平均真实波幅 (ATR)。
    """
    high_low = kline_data['high'] - kline_data['low']
    high_prev_close = np.abs(kline_data['high'] - kline_data['close'].shift(1))
    low_prev_prev_close = np.abs(kline_data['low'] - kline_data['close'].shift(1))  # Corrected typo: low_prev_close
    tr = pd.concat([high_low, high_prev_close, low_prev_prev_close], axis=1).max(axis=1)
    return tr.ewm(span=period, adjust=False).mean()


def is_bullish_engulfing(prev_candle: pd.Series, curr_candle: pd.Series) -> tuple[bool, float]:
    """
    判断是否为看涨吞没形态，并返回信号强度评分。
    金十反馈的严格标准：右边K线的实体部分和影线部分，均包含左边K线的实体和影线部分。
    即：
    1. 前K线为阴线，当前K线为阳线。
    2. 当前K线的开盘价低于或等于前K线的收盘价。
    3. 当前K线的收盘价高于或等于前K线的开盘价。
    4. 当前K线的最低点低于或等于前K线的最低点。
    5. 当前K线的最高点高于或等于前K线的最高点。
    6. 避免识别出非常小的K线。
    7. 当前K线的实体和总波幅相对于前K线应有显著放大。
    """
    is_prev_bearish = prev_candle['close'] < prev_candle['open']
    is_curr_bullish = curr_candle['close'] > curr_candle['open']

    if not (is_prev_bearish and is_curr_bullish):
        return False, 0.0

    prev_body_range = prev_candle['open'] - prev_candle['close']
    curr_body_range = curr_candle['close'] - curr_candle['open']

    # 实体包含条件 (金十反馈: 右边K线实体包含左边K线实体)
    # 当前K线开盘价 <= 前K线收盘价，且 当前K线收盘价 >= 前K线开盘价
    body_engulf_cond = (curr_candle['open'] <= prev_candle['close']) and \
                       (curr_candle['close'] >= prev_candle['open'])

    # 影线包含条件 (金十反馈: 右边K线影线包含左边K线影线)
    # 当前K线最低点 <= 前K线最低点，且 当前K线最高点 >= 前K线最高点
    wick_engulf_cond = (curr_candle['low'] <= prev_candle['low']) and \
                       (curr_candle['high'] >= prev_candle['high'])

    # 避免识别出非常小的K线，或吞没K线本身不够大
    min_wave_size_threshold = 0.5  # 最小总波幅
    if curr_candle['high'] - curr_candle['low'] < min_wave_size_threshold:
        return False, 0.0

    # 实体和总波幅的放大比例要求
    # 必须显著大于前一根K线，否则即使包含也可能力度不足
    if prev_body_range <= 0.001:  # 避免除以零或太小的实体
        return False, 0.0

    body_size_ratio = curr_body_range / prev_body_range
    curr_range = curr_candle['high'] - curr_candle['low']
    prev_range = prev_candle['high'] - prev_candle['low']
    range_ratio = curr_range / prev_range if prev_range > 0.001 else 1000

    # 最终判断：所有条件必须同时满足
    is_engulfing = (body_engulf_cond and wick_engulf_cond and
                    body_size_ratio >= 1.2 and  # 实体明显大于前K线实体
                    range_ratio >= 1.1)  # 总波幅明显大于前K线总波幅

    score = 0.0
    if is_engulfing:
        # 评分逻辑：基础分 6.0 分 (因为条件更严格了)
        score = 6.0
        # 实体比率对分数的影响：1.2倍加0分，2.0倍加2分，最高加2分
        score += min(2.0, (body_size_ratio - 1.2) * 10 / 0.8)
        # 总波幅比率对分数的影响：1.1倍加0分，1.8倍加1分，最高加1分
        score += min(1.0, (range_ratio - 1.1) * 10 / 0.7)

        # 如果当前K线的收盘价显著高于前K线的最高点（强劲吞没）
        if curr_candle['close'] > prev_candle['high'] * 1.002:
            score += 1.0

        # 限定分数范围 0-10
        score = round(min(10.0, max(0.0, score)), 2)

    return is_engulfing, score


def is_bearish_engulfing(prev_candle: pd.Series, curr_candle: pd.Series) -> tuple[bool, float]:
    """
    判断是否为看跌吞没形态，并返回信号强度评分。
    金十反馈的严格标准：右边K线的实体部分和影线部分，均包含左边K线的实体和影线部分。
    即：
    1. 前K线为阳线，当前K线为阴线。
    2. 当前K线的开盘价高于或等于前K线的收盘价。
    3. 当前K线的收盘价低于或等于前K线的开盘价。
    4. 当前K线的最低点低于或等于前K线的最低点。
    5. 当前K线的最高点高于或等于前K线的最高点。
    6. 避免识别出非常小的K线。
    7. 当前K线的实体和总波幅相对于前K线应有显著放大。
    """
    is_prev_bullish = prev_candle['close'] > prev_candle['open']
    is_curr_bearish = curr_candle['close'] < curr_candle['open']

    if not (is_prev_bullish and is_curr_bearish):
        return False, 0.0

    prev_body_range = prev_candle['close'] - prev_candle['open']
    curr_body_range = curr_candle['open'] - curr_candle['close']

    # 实体包含条件 (金十反馈: 右边K线实体包含左边K线实体)
    # 当前K线开盘价 >= 前K线收盘价，且 当前K线收盘价 <= 前K线开盘价
    body_engulf_cond = (curr_candle['open'] >= prev_candle['close']) and \
                       (curr_candle['close'] <= prev_candle['open'])

    # 影线包含条件 (金十反馈: 右边K线影线包含左边K线影线)
    # 当前K线最低点 <= 前K线最低点，且 当前K线最高点 >= 前K线最高点
    wick_engulf_cond = (curr_candle['low'] <= prev_candle['low']) and \
                       (curr_candle['high'] >= prev_candle['high'])

    min_wave_size_threshold = 0.5
    if curr_candle['high'] - curr_candle['low'] < min_wave_size_threshold:
        return False, 0.0

    # 实体和总波幅的放大比例要求
    if prev_body_range <= 0.001:
        return False, 0.0

    body_size_ratio = curr_body_range / prev_body_range
    curr_range = curr_candle['high'] - curr_candle['low']
    prev_range = prev_candle['high'] - prev_candle['low']
    range_ratio = curr_range / prev_range if prev_range > 0.001 else 1000

    # 最终判断：所有条件必须同时满足
    is_engulfing = (body_engulf_cond and wick_engulf_cond and
                    body_size_ratio >= 1.2 and
                    range_ratio >= 1.1)

    score = 0.0
    if is_engulfing:
        score = 6.0
        score += min(2.0, (body_size_ratio - 1.2) * 10 / 0.8)
        score += min(1.0, (range_ratio - 1.1) * 10 / 0.7)

        # 如果当前K线的收盘价显著低于前K线的最低点（强劲吞没）
        if curr_candle['close'] < prev_candle['low'] * 0.998:
            score += 1.0

        score = round(min(10.0, max(0.0, score)), 2)

    return is_engulfing, score


def is_pinbar(candle: pd.Series) -> tuple[bool, float, str]:
    """
    判断是否为Pinbar形态，并返回信号强度评分和具体Pinbar类型。
    金十反馈标准：影线占比 ≥ 2/3，实体占总波幅 ≤ 40%，最长影线是短影线至少2倍。
    """
    body = abs(candle['close'] - candle['open'])
    total_range = candle['high'] - candle['low']

    if total_range == 0:
        return False, 0.0, ""

    upper_wick = candle['high'] - max(candle['close'], candle['open'])
    lower_wick = min(candle['close'], candle['open']) - candle['low']

    longest_wick = max(upper_wick, lower_wick)
    shortest_wick = min(upper_wick, lower_wick)

    longest_wick_ratio = longest_wick / total_range
    wick_ratio_threshold = 2 / 3  # 最长影线至少占总波幅的2/3

    body_ratio = body / total_range
    body_ratio_threshold = 0.4  # 实体占总波幅不能超过40%

    min_total_range = 1.0  # 最小总波幅，避免小十字星
    if total_range < min_total_range:
        return False, 0.0, ""

    # 最长影线是短影线的至少2倍 (避免锤头/射击之星变成十字星)
    wick_balance_ratio = longest_wick / (shortest_wick + 0.001)  # 加0.001避免除以零
    min_wick_balance_ratio = 2.0

    is_a_pinbar = (longest_wick_ratio >= wick_ratio_threshold and
                   body_ratio <= body_ratio_threshold and
                   wick_balance_ratio >= min_wick_balance_ratio)

    score = 0.0
    pinbar_type = ""

    if is_a_pinbar:
        # 评分逻辑：基础分 5.0 分
        score = 5.0
        # 最长影线占比对分数的影响：越接近1分数越高 (2/3 -> 0分, 0.9 -> 4分)
        score += min(4.0, (longest_wick_ratio - wick_ratio_threshold) * 10 / (0.9 - wick_ratio_threshold))
        # 实体占比对分数的影响：实体越小分数越高 (0.4 -> 0分, 0.1 -> 2分)
        score += min(2.0, (body_ratio_threshold - body_ratio) * 10 / (body_ratio_threshold - 0.1))

        # 如果影线占比超过 90% 以上，额外高分（强烈信号）
        if longest_wick_ratio >= 0.90:
            score += 2.0

            # 判断是看涨Pinbar还是看跌Pinbar
        if upper_wick < lower_wick:  # 下影线长，实体靠近上方 -> 看涨Pinbar (锤子)
            pinbar_type = "看涨Pinbar"
            # 如果是看涨Pinbar，且收盘价高于开盘价（阳线），加分
            if candle['close'] > candle['open']:
                score += 0.5
        else:  # 上影线长，实体靠近下方 -> 看跌Pinbar (射击之星)
            pinbar_type = "看跌Pinbar"
            # 如果是看跌Pinbar，且收盘价低于开盘价（阴线），加分
            if candle['close'] < candle['open']:
                score += 0.5

        score = round(min(10.0, max(0.0, score)), 2)

    return is_a_pinbar, score, pinbar_type


def calculate_atr(kline_data: pd.DataFrame, period: int = 20) -> pd.Series:
    high_low = kline_data['high'] - kline_data['low']
    high_prev_close = np.abs(kline_data['high'] - kline_data['close'].shift(1))
    low_prev_close = np.abs(kline_data['low'] - kline_data['close'].shift(1))
    tr = pd.concat([high_low, high_prev_close, low_prev_close], axis=1).max(axis=1)
    return tr.ewm(span=period, adjust=False).mean()


def analyze_fractal_pattern(kline_data: pd.DataFrame, i: int, atr_series: pd.Series) -> tuple[bool, str, float]:
    if i < 1 or i >= len(kline_data) - 1: return False, "", 0.0
    left_candle, middle_candle, right_candle = kline_data.iloc[i - 1], kline_data.iloc[i], kline_data.iloc[i + 1]

    is_top_fractal = (middle_candle['high'] > left_candle['high'] and middle_candle['high'] > right_candle['high']) and \
                     (middle_candle['low'] > left_candle['low'] and middle_candle['low'] > right_candle['low'])
    is_bottom_fractal = (middle_candle['low'] < left_candle['low'] and middle_candle['low'] < right_candle['low']) and \
                        (middle_candle['high'] < left_candle['high'] and middle_candle['high'] < right_candle['high'])

    if not (is_top_fractal or is_bottom_fractal): return False, "", 0.0

    # 评分逻辑保留，但最终名称简化
    quality_tags_count = 0
    right_body = abs(right_candle['close'] - right_candle['open'])
    right_range = right_candle['high'] - right_candle['low']
    atr_value = atr_series.iloc[i + 1]
    if atr_value > 0 and right_body > atr_value: quality_tags_count += 1
    if right_range > 0 and (right_body / right_range) >= 0.7: quality_tags_count += 1

    base_name = "顶分型" if is_top_fractal else "底分型"
    score = 7.0 + quality_tags_count * 1.5

    return True, base_name, score


def analyze_inside_bar_breakout(kline_data: pd.DataFrame, i: int, atr_series: pd.Series) -> tuple[
    bool, str, int, float]:
    if i < 1 or i >= len(kline_data) - 3: return False, "", -1, 0.0
    mother_candle, inside_candle = kline_data.iloc[i - 1], kline_data.iloc[i]
    is_wick_inside = mother_candle['high'] >= inside_candle['high'] and mother_candle['low'] <= inside_candle['low']
    is_body_inside = max(mother_candle['open'], mother_candle['close']) >= max(inside_candle['open'],
                                                                               inside_candle['close']) and \
                     min(mother_candle['open'], mother_candle['close']) <= min(inside_candle['open'],
                                                                               inside_candle['close'])
    if not (is_wick_inside and is_body_inside): return False, "", -1, 0.0

    for j in range(1, 4):
        if i + j >= len(kline_data): break
        breakout_candle = kline_data.iloc[i + j]
        is_up_break = breakout_candle['close'] > inside_candle['high']
        is_down_break = breakout_candle['close'] < inside_candle['low']
        if is_up_break or is_down_break:
            quality_tags_count = 0
            if (mother_candle['high'] - mother_candle['low']) > atr_series.iloc[i - 1]: quality_tags_count += 1
            breakout_body = abs(breakout_candle['close'] - breakout_candle['open'])
            breakout_range = breakout_candle['high'] - breakout_candle['low']
            if breakout_range > 0 and (breakout_body / breakout_range) >= 0.7: quality_tags_count += 1

            base_name = "孕线上破" if is_up_break else "孕线下破"
            score = 6.5 + quality_tags_count * 1.5

            return True, base_name, i + j, score
    return False, "", -1, 0.0

def scan_signals(
    kline_data: pd.DataFrame,
    period_atr: int = 20,
    signal_window: Optional[int] = None,
    max_signals: int = 3
) -> list:
    """
    扫描信号（分型、孕线、吞没、Pinbar），返回最新的 max_signals 个信号。
    ✅ 新增规则：最新正在形成的K线不参与识别。
    """
    if len(kline_data) < period_atr + 1:
        return []

    atr_series = calculate_atr(kline_data, period=period_atr)

    # 设定回溯起点
    start_index = 0
    if signal_window is not None and signal_window > 0:
        start_index = max(0, len(kline_data) - signal_window)

    # 最新 K 线不参与信号识别
    end_index = len(kline_data) - 1  # 不包括最后一根

    signals_found: list[dict] = []

    # 正向扫描（旧 -> 新）
    for i in range(start_index, end_index):
        local_signals: list[dict] = []

        # -------------------------
        # 1) 孕线突破
        is_ib, type_ib, breakout_idx, score_ib = analyze_inside_bar_breakout(kline_data, i, atr_series)
        if is_ib and breakout_idx < end_index:  # 确保突破K线已收线
            signal_candle = kline_data.iloc[breakout_idx]
            stop_loss = kline_data.iloc[i]['low'] if "上破" in type_ib else kline_data.iloc[i]['high']
            local_signals.append({
                "signal_type": type_ib,
                "score": score_ib,
                "time": signal_candle.name.isoformat(),
                "kline_index": breakout_idx,
                "signal_close_price": signal_candle['close'],
                "stop_loss": round(stop_loss, 4)
            })

        # -------------------------
        # 2) 分型
        is_frac, type_frac, score_frac = analyze_fractal_pattern(kline_data, i, atr_series)
        if is_frac and i + 1 < end_index:  # 分型信号展示在i+1根K线
            signal_candle = kline_data.iloc[i + 1]
            stop_loss = signal_candle['close']
            local_signals.append({
                "signal_type": type_frac,
                "score": score_frac,
                "time": signal_candle.name.isoformat(),
                "kline_index": i + 1,
                "signal_close_price": signal_candle['close'],
                "stop_loss": round(stop_loss, 4)
            })

        # -------------------------
        # 3) 吞没
        if i >= 1:
            prev_candle, curr_candle = kline_data.iloc[i - 1], kline_data.iloc[i]
            if i < end_index:  # 确保当前K线已收线
                is_bull, score_bull = is_bullish_engulfing(prev_candle, curr_candle)
                if is_bull:
                    local_signals.append({
                        "signal_type": "看涨吞没",
                        "score": score_bull,
                        "time": curr_candle.name.isoformat(),
                        "kline_index": i,
                        "signal_close_price": curr_candle['close'],
                        "stop_loss": round(curr_candle['low'], 4)
                    })
                is_bear, score_bear = is_bearish_engulfing(prev_candle, curr_candle)
                if is_bear:
                    local_signals.append({
                        "signal_type": "看跌吞没",
                        "score": score_bear,
                        "time": curr_candle.name.isoformat(),
                        "kline_index": i,
                        "signal_close_price": curr_candle['close'],
                        "stop_loss": round(curr_candle['high'], 4)
                    })

        # -------------------------
        # 4) Pinbar
        candle = kline_data.iloc[i]
        if i < end_index:  # 确保已收线
            is_pin, score_pin, pin_type = is_pinbar(candle)
            if is_pin:
                stop_loss = candle['low'] if "看涨" in pin_type else candle['high']
                local_signals.append({
                    "signal_type": pin_type,
                    "score": score_pin,
                    "time": candle.name.isoformat(),
                    "kline_index": i,
                    "signal_close_price": candle['close'],
                    "stop_loss": round(stop_loss, 4)
                })

        # -------------------------
        # 合并到全局结果，保留最新 max_signals 个
        for sig in local_signals:
            signals_found.append(sig)
            if len(signals_found) > max_signals:
                signals_found = signals_found[-max_signals:]

    # 返回从新到旧顺序
    return sorted(signals_found[-max_signals:], key=lambda x: x['kline_index'], reverse=True)


