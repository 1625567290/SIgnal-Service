#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trend classification with Chinese report + recent-window regression plot
- No Excel output; results printed to terminal (English + Chinese)
- Recent 30-bar window regression chart: overall fit + +/- band + pivot regressions
Author: ChatGPT
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('TkAgg') # 或者 'Qt5Agg'
from typing import List, Dict, Any, Tuple

# ----------------- Synthetic data generation -----------------
def generate_synthetic_price(N: int = 600, seed: int = 42) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    np.random.seed(seed)
    price = np.zeros(N)
    price[0] = 100.0
    for i in range(1, N):
        if 100 <= i < 200:
            price[i] = price[i-1] + 0.12 + np.random.normal(scale=0.3)   # strong uptrend
        elif 300 <= i < 380:
            price[i] = price[i-1] - 0.10 + np.random.normal(scale=0.25)  # downtrend
        elif 200 <= i < 300:
            price[i] = price[i-1] + (0.02 * np.sin(i*0.5)) + np.random.normal(scale=0.6)  # oscillating up
        else:
            price[i] = price[i-1] + np.random.normal(scale=0.5)  # noise / neutral
    high = price + np.abs(np.random.normal(scale=0.2, size=N)) + 0.05
    low = price - np.abs(np.random.normal(scale=0.2, size=N)) - 0.05
    close = price.copy()
    return high, low, close

# ----------------- Feature extraction -----------------
def linear_fit_and_stats(y: np.ndarray) -> Dict[str, float]:
    n = len(y)
    if n < 2:
        return {"slope": 0.0, "intercept": float(np.mean(y) if len(y) else 0.0),
                "r2": 0.0, "resid_std": 0.0}
    x = np.arange(n).astype(float)
    a, b = np.polyfit(x, y, 1)
    yhat = a * x + b
    ss_res = np.sum((y - yhat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else 0.0
    resid_std = float(np.sqrt(ss_res / max(1, n - 2)))
    return {"slope": float(a), "intercept": float(b), "r2": float(r2), "resid_std": resid_std}

def zero_crossings_count(detrended: np.ndarray) -> int:
    s = np.sign(detrended)
    for i in range(1, len(s)):
        if s[i] == 0:
            s[i] = s[i-1]
    changes = int(np.sum(s[1:] * s[:-1] < 0))
    return changes

def extract_window_features(prices: np.ndarray) -> Dict[str, float]:
    y = np.asarray(prices).astype(float)
    n = len(y)
    fit = linear_fit_and_stats(y)
    slope = fit["slope"]
    r2 = fit["r2"]
    resid_std = fit["resid_std"]
    amp = float(np.max(y) - np.min(y)) if len(y) > 0 else 0.0
    mean_p = float(np.mean(y)) if len(y) > 0 else 0.0
    net_ret = float((y[-1] - y[0]) / mean_p) if mean_p != 0 else 0.0
    slope_norm = float(slope / mean_p) if mean_p != 0 else 0.0
    detrended = y - (fit["slope"] * np.arange(n) + fit["intercept"])
    zc = zero_crossings_count(detrended)
    volatility_ratio = float(resid_std / (abs(slope) * n) if (abs(slope) * n) > 1e-12 else 1e9)
    features = {
        "slope": slope,
        "slope_norm": slope_norm,
        "r2": r2,
        "resid_std": resid_std,
        "amp": amp,
        "net_ret": net_ret,
        "zero_crossings": zc,
        "volatility_ratio": volatility_ratio,
        "mean_price": mean_p,
        "n": n
    }
    return features

# ----------------- Refined rule-based classifier -----------------
def classify_window_refined(features: Dict[str, float],
                            r_trend: float = 0.65, s_trend: float = 0.0015,
                            z_high: int = 5, volr_high: float = 2.0,
                            net_high: float = 0.01, net_low: float = 0.004) -> str:
    r2 = features['r2']
    slope_norm = features['slope_norm']
    net = features['net_ret']
    zc = features['zero_crossings']
    volr = features['volatility_ratio']
    n = features['n']
    trend_amp = abs(features['slope'])*n
    amp = features['amp'] if features['amp'] > 1e-12 else 1.0
    trend_amp_ratio = trend_amp / amp

    # 1) strong oscillation detection
    if (zc >= z_high) or (volr >= volr_high):
        if net >= net_high:
            return 'osc_up'
        elif net <= -net_high:
            return 'osc_down'
        elif slope_norm > 0 and trend_amp_ratio > 0.65:
            return 'bullish'
        elif slope_norm < 0 and trend_amp_ratio > 0.65:
            return 'bearish'
        else:
            return 'osc_neutral'

    # 2) trend detection
    if (r2 >= r_trend) and (abs(slope_norm) >= s_trend) and (trend_amp_ratio >= 0.4):
        return 'bullish' if slope_norm > 0 else 'bearish'

    # 3) directional weak oscillation
    if net >= net_low:
        return 'osc_up'
    if net <= -net_low:
        return 'osc_down'
    return 'osc_neutral'

# ----------------- Sliding-window classification -----------------
def classify_all_windows(prices: np.ndarray, window: int = 30, step: int = 1) -> pd.DataFrame:
    n = len(prices)
    rows = []
    for end in range(window - 1, n, step):
        start = end - window + 1
        w = prices[start:end+1]
        feats = extract_window_features(w)
        label = classify_window_refined(feats)
        row = {"start": int(start), "end": int(end), **feats, "label": label}
        rows.append(row)
    df = pd.DataFrame(rows)
    return df

# ----------------- Pivot detection and regression helpers -----------------
def is_pivot_high_at(i: int, highs: np.ndarray, left: int = 5, right: int = 5) -> bool:
    if i - left < 0 or i + right >= len(highs):
        return False
    center = highs[i]
    window = highs[i - left: i + right + 1]
    return center >= np.max(window)

def is_pivot_low_at(i: int, lows: np.ndarray, left: int = 5, right: int = 5) -> bool:
    if i - left < 0 or i + right >= len(lows):
        return False
    center = lows[i]
    window = lows[i - left: i + right + 1]
    return center <= np.min(window)

def regress_on_points(ticks: List[int], prices: List[float]) -> Dict[str, Any]:
    if len(ticks) < 2:
        return {"a": 0.0, "b": 0.0, "r2": 0.0, "resid_std": 0.0, "n": len(ticks)}
    x = np.array(ticks, dtype=float)
    y = np.array(prices, dtype=float)
    A = np.vstack([x, np.ones_like(x)]).T
    a, b = np.linalg.lstsq(A, y, rcond=None)[0]
    yhat = a * x + b
    ss_res = float(np.sum((y - yhat)**2))
    ss_tot = float(np.sum((y - y.mean())**2))
    r2 = 1 - ss_res / ss_tot if ss_tot != 0 else 0.0
    resid_std = float(np.sqrt(ss_res / max(1, len(y) - 2)))
    return {"a": float(a), "b": float(b), "r2": float(r2), "resid_std": resid_std, "n": len(ticks)}

def compute_pivot_regressions_for_window(global_high: np.ndarray, global_low: np.ndarray, window_start: int, window_end: int, left: int = 5, right: int = 5) -> Dict[str, Any]:
    top_ticks, top_prices, bot_ticks, bot_prices = [], [], [], []
    for i in range(window_start, window_end + 1):
        if is_pivot_high_at(i, global_high, left, right):
            top_ticks.append(i)
            top_prices.append(float(global_high[i]))
        if is_pivot_low_at(i, global_low, left, right):
            bot_ticks.append(i)
            bot_prices.append(float(global_low[i]))
    top_res = regress_on_points(top_ticks, top_prices)
    bot_res = regress_on_points(bot_ticks, bot_prices)
    return {"top": {"ticks": top_ticks, "prices": top_prices, **top_res},
            "bottom": {"ticks": bot_ticks, "prices": bot_prices, **bot_res}}

def trendline_decision_from_reg(res: Dict[str, Any], recent_mean_price: float, slope_norm_thresh: float = 0.0008, r2_thresh: float = 0.5, min_points: int = 3) -> Any:
    a = res.get("a", 0.0)
    r2 = res.get("r2", 0.0)
    n = res.get("n", 0)
    slope_norm = (a / recent_mean_price) if recent_mean_price != 0 else 0.0
    if n >= min_points and r2 >= r2_thresh and abs(slope_norm) >= slope_norm_thresh:
        return "bullish" if a > 0 else "bearish"
    return None

# ----------------- Plot helpers (recent-window regression with bands + pivot lines) -----------------
def plot_recent_with_regression(close: np.ndarray, recent_start: int, recent_end: int,
                                pivot_regs: Dict[str, Any], std_offset: float = 0.5):
    x_abs = np.arange(recent_start, recent_end + 1)
    y = close[recent_start:recent_end+1]
    n = len(y)
    # overall linear fit on the window (x = 0..n-1 for local)
    local_x = np.arange(n).astype(float)
    a_local, b_local = np.polyfit(local_x, y, 1)
    yhat_local = a_local * local_x + b_local
    ss_res = float(np.sum((y - yhat_local)**2))
    resid_std = float(np.sqrt(ss_res / max(1, n - 2)))
    o = resid_std * std_offset

    plt.figure(figsize=(10, 4))
    plt.plot(x_abs, y, label="close (recent)", linewidth=1.5)
    # plot mid line (transform local x to absolute x)
    y_mid_abs = a_local * (local_x + recent_start - recent_start) + b_local  # equals yhat_local
    plt.plot(x_abs, yhat_local, linestyle="--", linewidth=1.5, label=f"window fit (slope={a_local:.5f})")

    # plot bands mid +/- o
    plt.plot(x_abs, yhat_local + o, linestyle=":", linewidth=1.2, label=f"+{std_offset}*resid_std")
    plt.plot(x_abs, yhat_local - o, linestyle=":", linewidth=1.2, label=f"-{std_offset}*resid_std")
    plt.fill_between(x_abs, yhat_local - o, yhat_local + o, color='gray', alpha=0.12)

    # plot pivot regressions (if available)
    colors = {"top": "red", "bottom": "green"}
    for key in ("top", "bottom"):
        reg = pivot_regs.get(key, {})
        ticks = reg.get("ticks", [])
        if len(ticks) >= 2:
            a = reg.get("a", 0.0)
            b = reg.get("b", 0.0)
            xs = np.arange(recent_start, recent_end + 1)
            ys = a * xs + b
            plt.plot(xs, ys, color=colors[key], linestyle="--", linewidth=1.3, label=f"{key} pivot reg (n={reg.get('n',0)})")

            # also mark pivot points
            px = np.array(reg.get("ticks", []), dtype=int)
            py = np.array(reg.get("prices", []), dtype=float)
            # only plot those inside the recent window
            mask = (px >= recent_start) & (px <= recent_end)
            if mask.any():
                plt.scatter(px[mask], py[mask], color=colors[key], s=30, edgecolor='k', zorder=3)

    plt.title("Recent 30-bar window: overall fit + bands + pivot regressions")
    plt.xlabel("Bar index")
    plt.ylabel("Price")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.show()

# ----------------- Main -----------------
def main(show_plots: bool = True, recent_table_rows: int = 50, std_offset: float = 0.5):
    high, low, close = generate_synthetic_price(N=600, seed=42)

    WINDOW = 30
    df = classify_all_windows(close, window=WINDOW, step=1)
    df["trend_amp"] = df["slope"].abs() * df["n"]
    df["trend_amp_ratio"] = df["trend_amp"] / df["amp"].replace(0, np.nan)

    # recent window
    recent_end = len(close) - 1
    recent_start = recent_end - WINDOW + 1
    pivot_regs = compute_pivot_regressions_for_window(high, low, recent_start, recent_end, left=5, right=5)
    recent_feats = extract_window_features(close[recent_start:recent_end+1])
    rule_label = classify_window_refined(recent_feats)
    mean_price_recent = float(np.mean(close[recent_start:recent_end+1]))
    top_decision = trendline_decision_from_reg(pivot_regs["top"], mean_price_recent)
    bot_decision = trendline_decision_from_reg(pivot_regs["bottom"], mean_price_recent)

    final_label = rule_label
    if top_decision and bot_decision:
        final_label = top_decision if pivot_regs["top"]["n"] >= pivot_regs["bottom"]["n"] else bot_decision
    elif top_decision:
        final_label = top_decision
    elif bot_decision:
        final_label = bot_decision

    # Terminal output (English)
    print("\n===== Trend classification summary (terminal) =====\n")
    print("Total windows:", len(df))
    print("\nLabel counts:")
    print(df["label"].value_counts().to_string())
    print("\nRecent window indices: start =", recent_start, ", end =", recent_end)
    print("\nRecent window features:")
    for k, v in recent_feats.items():
        if isinstance(v, float):
            print(f"  {k:15s}: {v:.6f}")
        else:
            print(f"  {k:15s}: {v}")
    print("\nRule-based label for recent window:", rule_label)
    print("Pivot regression (top):", pivot_regs["top"])
    print("Pivot regression (bottom):", pivot_regs["bottom"])
    print("Final combined label for recent window:", final_label)

    # 中文报告（终端输出）
    print("\n===== 中文报告 =====\n")
    print("最近窗口（30根K线）索引：start =", recent_start, ", end =", recent_end)
    print("判断结果（综合规则 + Pivot 回归） =>", final_label)
    print("\n主要特征（数值说明）：")
    print(f"• 线性斜率（slope）: {recent_feats['slope']:.6f}（每根 bar 的绝对斜率）")
    print(f"• 归一化斜率（slope_norm）: {recent_feats['slope_norm']:.6f}（相对均价的每-bar 斜率）")
    print(f"• 决定系数 R²（r2）: {recent_feats['r2']:.6f}（拟合解释度）")
    print(f"• 残差标准差（resid_std）: {recent_feats['resid_std']:.6f}")
    print(f"• 区间振幅（amp, max-min）: {recent_feats['amp']:.6f}")
    print(f"• 净收益（net_ret）: {recent_feats['net_ret']:.6%}")
    print(f"• 去趋势后的穿零次数（zero_crossings）: {int(recent_feats['zero_crossings'])}")
    print(f"• 波动比（volatility_ratio）: {recent_feats['volatility_ratio']:.6f}")
    print(f"• 线性位移占振幅比（trend_amp_ratio）: {((abs(recent_feats['slope'])*recent_feats['n'])/recent_feats['amp'] if recent_feats['amp']>0 else float('nan')):.4f}")

    # 解释性结论
    print("\n解释（中文）：")
    # Reasoning sentences depending on final_label
    if final_label == "bullish":
        print("结论：检测到较明显的多头趋势（上升）。理由：R² 较高、斜率为正且线性位移对区间振幅贡献较大，且振荡特征不强。")
    elif final_label == "bearish":
        print("结论：检测到较明显的空头趋势（下降）。理由：R² 较高、斜率为负且线性位移对区间振幅贡献较大，且振荡特征不强。")
    elif final_label == "osc_up":
        print("结论：检测为“振荡上行”。理由：区间内存在较明显的振荡（zero_crossings 较多或残差偏大），但净收益为正或整体斜率为正，表现为“总体向上但伴随振荡”。")
    elif final_label == "osc_down":
        print("结论：检测为“振荡下行”。理由：区间内存在较明显的振荡，但净收益为负或整体斜率为负，表现为“总体向下但伴随振荡”。")
    else:
        print("结论：检测为“振荡中性”。理由：无明显单边趋势，R² 不高或振荡占主要成分，净收益接近 0。")

    # pivot regression summary in Chinese
    print("\nPivot 回归（窗口内 pivot 点回归结果）：")
    top = pivot_regs["top"]
    bot = pivot_regs["bottom"]
    print(f"Top pivot 回归：points={top.get('n',0)}, r2={top.get('r2',0):.4f}, slope={top.get('a',0):.6f}")
    print(f"Bottom pivot 回归：points={bot.get('n',0)}, r2={bot.get('r2',0):.4f}, slope={bot.get('a',0):.6f}")
    print("\n建议（中文）：")
    print("- 若你偏好更保守的趋势判断，可提高 r_trend 阈值（例如 0.7-0.8），并提高 trend_amp_ratio 的阈值；")
    print("- 若想减少短期标签切换，可对窗口标签做时间平滑（如多数投票或需要连续 k 窗一致才转换）；")
    print("- 若有人工标签数据，建议用上述特征训练监督模型来获得更稳健的边界。")

    # Print recent windows table
    nrows = min(len(df), recent_table_rows)
    print(f"\n最近 {nrows} 个窗口一览（列：start,end,label,slope_norm,r2,zero_crossings,net_ret,trend_amp_ratio）：\n")
    disp_cols = ["start","end","label","slope_norm","r2","zero_crossings","net_ret","trend_amp_ratio"]
    tail_df = df.tail(nrows)[disp_cols].copy()
    tail_df[["slope_norm","r2","net_ret","trend_amp_ratio"]] = tail_df[["slope_norm","r2","net_ret","trend_amp_ratio"]].round(6)
    # reformat net_ret as percent string for nicer terminal output
    tail_df["net_ret"] = (tail_df["net_ret"] * 100).round(3).astype(str) + "%"
    print(tail_df.to_string(index=False))

    # optionally show plot
    if show_plots:
        plot_recent_with_regression(close, recent_start, recent_end, pivot_regs, std_offset=std_offset)

if __name__ == "__main__":
    # run with plots enabled so the recent regression chart is shown
    main(show_plots=True, recent_table_rows=50, std_offset=0.5)
