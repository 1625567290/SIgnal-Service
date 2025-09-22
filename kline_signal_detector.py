# kline_signal_detector.py (V20-modified)
import pandas as pd
import numpy as np
from typing import Optional

# ----------------------------
# Helper / config
# ----------------------------
EPS = 1e-9
APPROX_TOL = 0.05  # 5% 人眼近似容差

# ----------------------------
# ATR
# ----------------------------
def calculate_atr(kline_data: pd.DataFrame, period: int = 20) -> pd.Series:
    """
    计算平均真实波幅 (ATR)。
    """
    high_low = kline_data['high'] - kline_data['low']
    high_prev_close = np.abs(kline_data['high'] - kline_data['close'].shift(1))
    low_prev_close = np.abs(kline_data['low'] - kline_data['close'].shift(1))
    tr = pd.concat([high_low, high_prev_close, low_prev_close], axis=1).max(axis=1)
    return tr.ewm(span=period, adjust=False).mean()

# ----------------------------
# Engulfing (含 5% 近似逻辑)
# ----------------------------
def is_bullish_engulfing(prev_candle: pd.Series, curr_candle: pd.Series) -> tuple[bool, float]:
    """
    看涨吞没（严格 + 近似容差）
    严格要求（默认）：curr 实体 & 影线 都包含 prev 对应部分，且体量放大（body_size_ratio>=1.2, range_ratio>=1.1）
    近似要求（5%容差）：当严格不满足时，允许 <=5% 的偏差（相对于前根的范围/实体），并放宽体量要求到 >=0.95
    """
    is_prev_bearish = prev_candle['close'] < prev_candle['open']
    is_curr_bullish = curr_candle['close'] > curr_candle['open']
    if not (is_prev_bearish and is_curr_bullish):
        return False, 0.0

    prev_body_range = prev_candle['open'] - prev_candle['close']  # prev bearish: positive
    curr_body_range = curr_candle['close'] - curr_candle['open']  # curr bullish: positive

    # 基本最小波幅过滤
    min_wave_size_threshold = 0.5
    if curr_candle['high'] - curr_candle['low'] < min_wave_size_threshold:
        return False, 0.0

    if prev_body_range <= 0.001:
        return False, 0.0

    curr_range = curr_candle['high'] - curr_candle['low']
    prev_range = prev_candle['high'] - prev_candle['low']
    body_size_ratio = curr_body_range / (prev_body_range + EPS)
    range_ratio = curr_range / (prev_range + EPS)

    # 严格包含条件
    body_engulf_cond = (curr_candle['open'] <= prev_candle['close'] + EPS) and (curr_candle['close'] >= prev_candle['open'] - EPS)
    wick_engulf_cond = (curr_candle['low'] <= prev_candle['low'] + EPS) and (curr_candle['high'] >= prev_candle['high'] - EPS)

    strict_engulfing = body_engulf_cond and wick_engulf_cond and (body_size_ratio >= 1.2) and (range_ratio >= 1.1)

    # 如果严格不满足，尝试近似容差判断（5%）
    tol = APPROX_TOL
    # 相对容差基于 prev_range / prev_body_range
    body_engulf_relaxed = (curr_candle['open'] <= prev_candle['close'] + tol * prev_body_range) and \
                          (curr_candle['close'] >= prev_candle['open'] - tol * prev_body_range)
    wick_engulf_relaxed = (curr_candle['low'] <= prev_candle['low'] + tol * prev_range) and \
                          (curr_candle['high'] >= prev_candle['high'] - tol * prev_range)

    # 或者“实体高度看起来差不多”的情况
    body_similar = abs(curr_body_range - prev_body_range) <= tol * max(prev_body_range, 1e-6)
    wick_similar = (abs(curr_candle['high'] - prev_candle['high']) <= tol * max(prev_range, 1e-6)) and \
                   (abs(curr_candle['low'] - prev_candle['low']) <= tol * max(prev_range, 1e-6))

    approx_engulfing = ((body_engulf_relaxed or body_similar) and (wick_engulf_relaxed or wick_similar)
                        and (body_size_ratio >= (1 - tol)) and (range_ratio >= (1 - tol)))

    is_engulfing = strict_engulfing or approx_engulfing

    score = 0.0
    if is_engulfing:
        # 区分严格与近似评分基线
        if strict_engulfing:
            score = 6.0
        else:
            score = 4.5  # 近似吞没基准分稍低

        # 增加根据比例的分数（对严格和近似都适用）
        score += min(2.0, max(0.0, (body_size_ratio - 1.2) * 10 / 0.8))  # 若小于1.2，表达式为负 -> 被 max(0, ...)
        score += min(1.0, max(0.0, (range_ratio - 1.1) * 10 / 0.7))

        # 额外强劲吞没加分（严格更有意义，但对近似也允许少量加分）
        if curr_candle['close'] > prev_candle['high'] * 1.002:
            score += 1.0

        score = round(min(10.0, max(0.0, score)), 2)

    return is_engulfing, score


def is_bearish_engulfing(prev_candle: pd.Series, curr_candle: pd.Series) -> tuple[bool, float]:
    """
    看跌吞没（严格 + 近似容差），对称实现。
    """
    is_prev_bullish = prev_candle['close'] > prev_candle['open']
    is_curr_bearish = curr_candle['close'] < curr_candle['open']
    if not (is_prev_bullish and is_curr_bearish):
        return False, 0.0

    prev_body_range = prev_candle['close'] - prev_candle['open']  # prev bullish: positive
    curr_body_range = curr_candle['open'] - curr_candle['close']  # curr bearish: positive

    min_wave_size_threshold = 0.5
    if curr_candle['high'] - curr_candle['low'] < min_wave_size_threshold:
        return False, 0.0

    if prev_body_range <= 0.001:
        return False, 0.0

    curr_range = curr_candle['high'] - curr_candle['low']
    prev_range = prev_candle['high'] - prev_candle['low']
    body_size_ratio = curr_body_range / (prev_body_range + EPS)
    range_ratio = curr_range / (prev_range + EPS)

    # 严格包含条件
    body_engulf_cond = (curr_candle['open'] >= prev_candle['close'] - EPS) and (curr_candle['close'] <= prev_candle['open'] + EPS)
    wick_engulf_cond = (curr_candle['low'] <= prev_candle['low'] + EPS) and (curr_candle['high'] >= prev_candle['high'] - EPS)

    strict_engulfing = body_engulf_cond and wick_engulf_cond and (body_size_ratio >= 1.2) and (range_ratio >= 1.1)

    tol = APPROX_TOL
    body_engulf_relaxed = (curr_candle['open'] >= prev_candle['close'] - tol * prev_body_range) and \
                          (curr_candle['close'] <= prev_candle['open'] + tol * prev_body_range)
    wick_engulf_relaxed = (curr_candle['low'] <= prev_candle['low'] + tol * prev_range) and \
                          (curr_candle['high'] >= prev_candle['high'] - tol * prev_range)

    body_similar = abs(curr_body_range - prev_body_range) <= tol * max(prev_body_range, 1e-6)
    wick_similar = (abs(curr_candle['high'] - prev_candle['high']) <= tol * max(prev_range, 1e-6)) and \
                   (abs(curr_candle['low'] - prev_candle['low']) <= tol * max(prev_range, 1e-6))

    approx_engulfing = ((body_engulf_relaxed or body_similar) and (wick_engulf_relaxed or wick_similar)
                        and (body_size_ratio >= (1 - tol)) and (range_ratio >= (1 - tol)))

    is_engulfing = strict_engulfing or approx_engulfing

    score = 0.0
    if is_engulfing:
        if strict_engulfing:
            score = 6.0
        else:
            score = 4.5
        score += min(2.0, max(0.0, (body_size_ratio - 1.2) * 10 / 0.8))
        score += min(1.0, max(0.0, (range_ratio - 1.1) * 10 / 0.7))
        if curr_candle['close'] < prev_candle['low'] * 0.998:
            score += 1.0
        score = round(min(10.0, max(0.0, score)), 2)

    return is_engulfing, score

# ----------------------------
# Pinbar (unchanged, kept as-is)
# ----------------------------
def is_pinbar(candle: pd.Series) -> tuple[bool, float, str]:
    """
    判断是否为Pinbar形态，并返回信号强度评分和具体Pinbar类型。
    标准：最长影线 >= 2/3 总波幅，实体 <= 40%，最长影线至少是短影线的2倍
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
    wick_ratio_threshold = 2 / 3

    body_ratio = body / total_range
    body_ratio_threshold = 0.4

    min_total_range = 1.0
    if total_range < min_total_range:
        return False, 0.0, ""

    wick_balance_ratio = longest_wick / (shortest_wick + 0.001)
    min_wick_balance_ratio = 2.0

    is_a_pinbar = (longest_wick_ratio >= wick_ratio_threshold and
                   body_ratio <= body_ratio_threshold and
                   wick_balance_ratio >= min_wick_balance_ratio)

    score = 0.0
    pinbar_type = ""

    if is_a_pinbar:
        score = 5.0
        score += min(4.0, (longest_wick_ratio - wick_ratio_threshold) * 10 / (0.9 - wick_ratio_threshold))
        score += min(2.0, (body_ratio_threshold - body_ratio) * 10 / (body_ratio_threshold - 0.1))
        if longest_wick_ratio >= 0.90:
            score += 2.0

        if upper_wick < lower_wick:
            pinbar_type = "看涨Pinbar"
            if candle['close'] > candle['open']:
                score += 0.5
        else:
            pinbar_type = "看跌Pinbar"
            if candle['close'] < candle['open']:
                score += 0.5

        score = round(min(10.0, max(0.0, score)), 2)

    return is_a_pinbar, score, pinbar_type

# ----------------------------
# Fractal (unchanged except small cleanup)
# ----------------------------
def analyze_fractal_pattern(kline_data: pd.DataFrame, i: int, atr_series: pd.Series) -> tuple[bool, str, float]:
    if i < 1 or i >= len(kline_data) - 1:
        return False, "", 0.0
    left_candle, middle_candle, right_candle = kline_data.iloc[i - 1], kline_data.iloc[i], kline_data.iloc[i + 1]

    is_top_fractal = (middle_candle['high'] > left_candle['high'] and middle_candle['high'] > right_candle['high']) and \
                     (middle_candle['low'] > left_candle['low'] and middle_candle['low'] > right_candle['low'])
    is_bottom_fractal = (middle_candle['low'] < left_candle['low'] and middle_candle['low'] < right_candle['low']) and \
                        (middle_candle['high'] < left_candle['high'] and middle_candle['high'] < right_candle['high'])

    if not (is_top_fractal or is_bottom_fractal):
        return False, "", 0.0

    quality_tags_count = 0
    right_body = abs(right_candle['close'] - right_candle['open'])
    right_range = right_candle['high'] - right_candle['low']
    # 防护：避免 i+1 越界
    atr_value = atr_series.iloc[i + 1] if (i + 1) < len(atr_series) else 0.0
    if atr_value > 0 and right_body > atr_value:
        quality_tags_count += 1
    if right_range > 0 and (right_body / right_range) >= 0.7:
        quality_tags_count += 1

    base_name = "顶分型" if is_top_fractal else "底分型"
    score = round(min(10.0, max(0.0, 7.0 + quality_tags_count * 1.5)), 2)

    return True, base_name, score

# ----------------------------
# Inside Bar Breakout (修改：**取消实体包含**，仅影线被包住)
# ----------------------------
def analyze_inside_bar_breakout(kline_data: pd.DataFrame, i: int, atr_series: pd.Series) -> tuple[bool, str, int, float]:
    """
    原逻辑：要求影线和实体都被包住（较严格）
    修改要求：只需要影线包含（mother.h >= inside.h && mother.l <= inside.l），取消实体包含检查。
    返回： (是否, 名称, 突破 kline index, score)
    """
    if i < 1 or i >= len(kline_data) - 3:
        return False, "", -1, 0.0

    mother_candle, inside_candle = kline_data.iloc[i - 1], kline_data.iloc[i]

    # 仅影线包含
    is_wick_inside = (mother_candle['high'] >= inside_candle['high']) and (mother_candle['low'] <= inside_candle['low'])
    if not is_wick_inside:
        return False, "", -1, 0.0

    # 在未来 3 根 K 内寻找突破
    for j in range(1, 4):
        if i + j >= len(kline_data):
            break
        breakout_candle = kline_data.iloc[i + j]
        is_up_break = breakout_candle['close'] > inside_candle['high']
        is_down_break = breakout_candle['close'] < inside_candle['low']
        if is_up_break or is_down_break:
            quality_tags_count = 0
            mother_range = (mother_candle['high'] - mother_candle['low'])
            if (i - 1) >= 0 and (mother_range > 0) and (atr_series.iloc[i - 1] > 0) and (mother_range > atr_series.iloc[i - 1]):
                quality_tags_count += 1
            breakout_body = abs(breakout_candle['close'] - breakout_candle['open'])
            breakout_range = breakout_candle['high'] - breakout_candle['low']
            if breakout_range > 0 and (breakout_body / breakout_range) >= 0.7:
                quality_tags_count += 1

            base_name = "孕线上破" if is_up_break else "孕线下破"
            score = round(min(10.0, max(0.0, 6.5 + quality_tags_count * 1.5)), 2)
            return True, base_name, i + j, score

    return False, "", -1, 0.0

# ----------------------------
# Priority helper
# ----------------------------
def signal_priority(signal_type: str) -> int:
    """
    返回优先级整数：Pinbar(4) > 孕线(3) > 吞没(2) > 分型(1) > 其他(0)
    """
    if "Pinbar" in signal_type:
        return 4
    if "孕线上破" in signal_type or "孕线下破" in signal_type or "孕线" in signal_type:
        return 3
    if "吞没" in signal_type:
        return 2
    if "分型" in signal_type:
        return 1
    return 0

# ----------------------------
# 主扫描函数（按优先级合并同根K线信号）
# ----------------------------
def scan_signals(
    kline_data: pd.DataFrame,
    period_atr: int = 20,
    signal_window: Optional[int] = None,
    max_signals: int = 3
) -> list:
    """
    扫描信号（Pinbar > 孕线 > 吞没 > 分型），返回最新的 max_signals 个信号。
    ✅ 最新正在形成的 K 线不参与识别（last bar excluded）
    """
    if len(kline_data) < period_atr + 1:
        return []

    atr_series = calculate_atr(kline_data, period=period_atr)

    # 回溯起点
    start_index = 0
    if signal_window is not None and signal_window > 0:
        start_index = max(0, len(kline_data) - signal_window)

    end_index = len(kline_data) - 1  # exclude last (正在形成)

    # 用 dict 按 kline_index 存储最优信号（处理同一根K线多信号的问题）
    best_signals_by_index: dict[int, dict] = {}

    # 正向扫描（旧 -> 新）
    for i in range(start_index, end_index):
        # 检测顺序：Pinbar -> 孕线 -> 吞没 -> 分型
        # 1) Pinbar (基于当前 i)
        if i < end_index:
            candle = kline_data.iloc[i]
            is_pin, score_pin, pin_type = is_pinbar(candle)
            if is_pin:
                kidx = i
                time_val = candle.name.isoformat() if hasattr(candle.name, 'isoformat') else str(candle.name)
                sig = {
                    "signal_type": pin_type,
                    "score": score_pin,
                    "time": time_val,
                    "kline_index": kidx,
                    "signal_close_price": candle['close'],
                    "stop_loss": round(candle['low'] if "看涨" in pin_type else candle['high'], 4)
                }
                # 合并到 best_signals_by_index
                existing = best_signals_by_index.get(kidx)
                if existing is None:
                    best_signals_by_index[kidx] = sig
                else:
                    # 若新优先级更高或分数更高则替换
                    if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                       (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                        best_signals_by_index[kidx] = sig

        # 2) 孕线突破（inside bar breakout）
        is_ib, type_ib, breakout_idx, score_ib = analyze_inside_bar_breakout(kline_data, i, atr_series)
        if is_ib and (breakout_idx < end_index):
            signal_candle = kline_data.iloc[breakout_idx]
            kidx = breakout_idx
            time_val = signal_candle.name.isoformat() if hasattr(signal_candle.name, 'isoformat') else str(signal_candle.name)
            stop_loss = (kline_data.iloc[i]['low'] if "上破" in type_ib else kline_data.iloc[i]['high'])
            sig = {
                "signal_type": type_ib,
                "score": score_ib,
                "time": time_val,
                "kline_index": kidx,
                "signal_close_price": signal_candle['close'],
                "stop_loss": round(stop_loss, 4)
            }
            existing = best_signals_by_index.get(kidx)
            if existing is None:
                best_signals_by_index[kidx] = sig
            else:
                if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                   (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                    best_signals_by_index[kidx] = sig

        # 3) 吞没（prev, curr = i-1, i）
        if i >= 1 and i < end_index:
            prev_candle, curr_candle = kline_data.iloc[i - 1], kline_data.iloc[i]
            is_bull, score_bull = is_bullish_engulfing(prev_candle, curr_candle)
            if is_bull:
                kidx = i
                time_val = curr_candle.name.isoformat() if hasattr(curr_candle.name, 'isoformat') else str(curr_candle.name)
                sig = {
                    "signal_type": "看涨吞没",
                    "score": score_bull,
                    "time": time_val,
                    "kline_index": kidx,
                    "signal_close_price": curr_candle['close'],
                    "stop_loss": round(curr_candle['low'], 4)
                }
                existing = best_signals_by_index.get(kidx)
                if existing is None:
                    best_signals_by_index[kidx] = sig
                else:
                    if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                       (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                        best_signals_by_index[kidx] = sig

            is_bear, score_bear = is_bearish_engulfing(prev_candle, curr_candle)
            if is_bear:
                kidx = i
                time_val = curr_candle.name.isoformat() if hasattr(curr_candle.name, 'isoformat') else str(curr_candle.name)
                sig = {
                    "signal_type": "看跌吞没",
                    "score": score_bear,
                    "time": time_val,
                    "kline_index": kidx,
                    "signal_close_price": curr_candle['close'],
                    "stop_loss": round(curr_candle['high'], 4)
                }
                existing = best_signals_by_index.get(kidx)
                if existing is None:
                    best_signals_by_index[kidx] = sig
                else:
                    if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                       (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                        best_signals_by_index[kidx] = sig

        # 4) 分型（fractal） 放到最后（优先级最低）
        is_frac, type_frac, score_frac = analyze_fractal_pattern(kline_data, i, atr_series)
        if is_frac and (i + 1) < end_index:
            signal_candle = kline_data.iloc[i + 1]
            middle_candle = kline_data.iloc[i] 
    
            kidx = i + 1
            time_val = signal_candle.name.isoformat() if hasattr(signal_candle.name, 'isoformat') else str(signal_candle.name)

            # 修改：按分型方向使用中间那根的极值止损
            if "顶分型" in type_frac:
                stop_loss_val = float(middle_candle['high'])
            else:  # 底分型
                stop_loss_val = float(middle_candle['low'])
            
            sig = {
                "signal_type": type_frac,
                "score": score_frac,
                "time": time_val,
                "kline_index": kidx,
                "signal_close_price": signal_candle['close'],
                "stop_loss": round(stop_loss_val, 4)
            }
            existing = best_signals_by_index.get(kidx)
            if existing is None:
                best_signals_by_index[kidx] = sig
            else:
                if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                   (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                    best_signals_by_index[kidx] = sig

    # 整理最终信号，按 kline_index 降序取最新 max_signals 个
    all_signals = list(best_signals_by_index.values())
    sorted_signals = sorted(all_signals, key=lambda x: x['kline_index'], reverse=True)
    return sorted_signals[:max_signals]

