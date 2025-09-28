# kline_signal_detector.py (V20-modified)
import pandas as pd
import numpy as np
from typing import Optional
from precision_utils import smart_round_by_type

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

        score = smart_round_by_type(min(10.0, max(0.0, score)), 'score', [prev_body_range, curr_body_range])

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
        score = smart_round_by_type(min(10.0, max(0.0, score)), 'score', [prev_body_range, curr_body_range])

    return is_engulfing, score

# ----------------------------
# Pinbar (unchanged, kept as-is)
# ----------------------------
def is_pinbar(candle: pd.Series):
    """
    Pinbar 判定（按新规则）：
    - 取上影线 = high - max(open, close)
    - 取下影线 = min(open, close) - low
    - 只要 max(上影线, 下影线) >= 2/3 * (high - low) 即判定为 Pinbar
    返回: (is_pinbar: bool, score: float, pinbar_type: str)
    """
    high, low, open_, close = candle['high'], candle['low'], candle['open'], candle['close']
    total = high - low
    if total <= 0:
        return False, 0.0, ""

    up_wick = high - max(open_, close)
    dn_wick = min(open_, close) - low
    longest = max(up_wick, dn_wick)

    # 阈值：2/3
    is_pin = (longest >= (2.0 / 3.0) * total)

    if not is_pin:
        return False, 0.0, ""

    # 类型：上影更长→看跌Pinbar；下影更长→看涨Pinbar
    pinbar_type = "看跌Pinbar" if up_wick >= dn_wick else "看涨Pinbar"

    # 简单评分：长影越接近 100% 越高，但不改变字段名，且范围仍控制在 0~10
    # （保持与现有“score”字段兼容；如果项目不依赖该分值，可忽略）
    ratio = longest / (total + 1e-9)  # 0.66 ~ 1.0
    score = 6.0 + (ratio - 2.0/3.0) * 12.0   # 2/3 → 6分，1.0 → 10分（线性）
    score = smart_round_by_type(max(0.0, min(10.0, score)), 'score', [high, low, open_, close])

    return True, score, pinbar_type


# ----------------------------
# Fractal (unchanged except small cleanup)
# ----------------------------
def analyze_fractal_pattern(kline_data: pd.DataFrame, i: int, atr_series: pd.Series) -> tuple[bool, str, float]:
    if i < 1 or i >= len(kline_data) - 1:
        return False, "", 0.0
    left_candle, middle_candle, right_candle = kline_data.iloc[i - 1], kline_data.iloc[i], kline_data.iloc[i + 1]

    is_top_fractal = (
        (middle_candle["high"] > left_candle["high"])
        and (middle_candle["high"] > right_candle["high"])
        and (middle_candle["low"] > left_candle["low"])
        and (middle_candle["low"] > right_candle["low"])
        and (right_candle["close"] < right_candle["open"])  # 顶分型要求右边是阴线
    )

    is_bottom_fractal = (
        (middle_candle["low"] < left_candle["low"])
        and (middle_candle["low"] < right_candle["low"])
        and (middle_candle["high"] < left_candle["high"])
        and (middle_candle["high"] < right_candle["high"])
        and (right_candle["close"] > right_candle["open"])  # 底分型要求右边是阳线
    )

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
    score = smart_round_by_type(min(10.0, max(0.0, 7.0 + quality_tags_count * 1.5)), 'score', [left_candle['high'], middle_candle['high'], right_candle['high']])

    return True, base_name, score

# ----------------------------
# Inside Bar Breakout (修改：**取消实体包含**，仅影线被包住)
# ----------------------------
def analyze_inside_bar_breakout(kline_data: pd.DataFrame, i: int, atr_series: pd.Series):
    """
    孕线（inside bar）+ 突破识别：
    - inside 根是 i，mother 根是 i-1
    - 未来最多 3 根寻找突破
    - 突破根必须 ≤ last_valid_idx（排除最后一根未收线K）
    返回: (ok: bool, name: str, breakout_idx: int, score: float)
    """
    n = len(kline_data)
    if i < 1 or n < 3:
        return False, "", -1, 0.0

    last_valid_idx = n - 2  # 最后一根不参与任何识别

    mother = kline_data.iloc[i - 1]
    inside = kline_data.iloc[i]

    # 仅影线包含（常见inside定义）
    if not ((mother['high'] >= inside['high']) and (mother['low'] <= inside['low'])):
        return False, "", -1, 0.0

    # 未来最多 3 根找突破，但突破根不能是最后一根
    for j in range(1, 4):
        bidx = i + j
        if bidx > last_valid_idx:
            break

        b = kline_data.iloc[bidx]
        up_break = b['close'] > inside['high']
        dn_break = b['close'] < inside['low']

        if up_break or dn_break:
            # 简易质量评分（保留 score 字段形态，兼容你现有结构）
            quality = 0
            mother_range = mother['high'] - mother['low']
            atr_ref = atr_series.iloc[i - 1] if (i - 1) < len(atr_series) else 0.0
            if mother_range > 0 and atr_ref > 0 and mother_range > atr_ref:
                quality += 1
            b_body = abs(b['close'] - b['open'])
            b_range = b['high'] - b['low']
            if b_range > 0 and (b_body / b_range) >= 0.7:
                quality += 1
            name = "孕线上破" if up_break else "孕线下破"
            score = smart_round_by_type(min(10.0, max(0.0, 6.5 + quality * 1.5)), 'score', [mother['high'], inside['high'], b['high']])
            return True, name, bidx, score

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

    n = len(kline_data)
    last_valid_idx = n - 2  # 统一：最后一根未收线K（索引 n-1）不参与任何识别


    # 回溯起点
    start_index = 0
    if signal_window is not None and signal_window > 0:
        start_index = max(0, len(kline_data) - signal_window)

    end_index = len(kline_data) - 1  # exclude last (正在形成)
   
    
    # 用 dict 按 kline_index 存储最优信号（处理同一根K线多信号的问题）
    best_signals_by_index: dict[int, dict] = {}

    # 正向扫描（旧 -> 新）
    for i in range(start_index, last_valid_idx + 1):
        # 检测顺序：Pinbar -> 孕线 -> 吞没 -> 分型
        # 1) Pinbar (基于当前 i)
        if i <= end_index:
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
                    "stop_loss": smart_round_by_type(candle['low'] if "看涨" in pin_type else candle['high'], 'price', [candle['open'], candle['close'], candle['high'], candle['low']])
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
        if is_ib and (breakout_idx <= last_valid_idx):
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
                "stop_loss": smart_round_by_type(stop_loss, 'price', [signal_candle['open'], signal_candle['close'], signal_candle['high'], signal_candle['low']])
            }
            existing = best_signals_by_index.get(kidx)
            if existing is None:
                best_signals_by_index[kidx] = sig
            else:
                if signal_priority(sig['signal_type']) > signal_priority(existing['signal_type']) or \
                   (signal_priority(sig['signal_type']) == signal_priority(existing['signal_type']) and sig['score'] > existing['score']):
                    best_signals_by_index[kidx] = sig

        # 3) 吞没（prev, curr = i-1, i）
        if i >= 1 and i <= end_index:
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
                    "stop_loss": smart_round_by_type(curr_candle['low'], 'price', [prev_candle['open'], prev_candle['close'], curr_candle['open'], curr_candle['close']])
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
                    "stop_loss": smart_round_by_type(curr_candle['high'], 'price', [prev_candle['open'], prev_candle['close'], curr_candle['open'], curr_candle['close']])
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
                "stop_loss": smart_round_by_type(stop_loss_val, 'price', [middle_candle['open'], middle_candle['close'], middle_candle['high'], middle_candle['low']])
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






