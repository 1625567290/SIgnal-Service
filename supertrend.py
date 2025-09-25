import pandas as pd
import numpy as np

def compute_true_range(df: pd.DataFrame) -> pd.Series:
    """计算 True Range"""
    high = df['High']
    low = df['Low']
    close = df['Close']
    prev_close = close.shift(1)

    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs()
    ], axis=1).max(axis=1)

    return tr


def rma(series: pd.Series, period: int) -> pd.Series:
    """Wilder's RMA (TradingView ATR 的默认实现)"""
    return series.ewm(alpha=1/period, adjust=False).mean()


def supertrend_tradingview(df: pd.DataFrame,
                           atr_period: int = 20,
                           multiplier: float = 5.0,
                           use_sma: bool = False) -> pd.DataFrame:
    """
    按 TradingView Pine Script 逻辑实现的 Supertrend
    输入 df 需包含 'High','Low','Close'
    输出新增列: 'Supertrend', 'UpperBand', 'LowerBand', 'BuySignal', 'SellSignal'
    """

    df = df.copy()
    hl2 = (df['High'] + df['Low']) / 2.0

    # === ATR ===
    tr = compute_true_range(df)
    if use_sma:
        atr = tr.rolling(window=atr_period, min_periods=atr_period).mean()
    else:
        atr = rma(tr, atr_period)

    # === 初始 up / dn ===
    up = hl2 - multiplier * atr
    dn = hl2 + multiplier * atr

    # 转换成 numpy 数组方便循环
    n = len(df)
    trend = np.full(n, 0, dtype=int)
    upper_band = np.full(n, np.nan)
    lower_band = np.full(n, np.nan)
    buy_signal = np.full(n, False)
    sell_signal = np.full(n, False)

    # 初始 trend = 1 (多头)
    trend[0] = 1
    up1 = up.copy()
    dn1 = dn.copy()

    for i in range(1, n):
        # === up / dn 更新逻辑 ===
        up_val = up.iloc[i]
        dn_val = dn.iloc[i]

        # 上轨更新：如果上一收盘价 > up1，则抬高上轨
        if df['Close'].iloc[i - 1] > up1.iloc[i - 1]:
            up1.iloc[i] = max(up_val, up1.iloc[i - 1])
        else:
            up1.iloc[i] = up_val

        # 下轨更新：如果上一收盘价 < dn1，则压低下轨
        if df['Close'].iloc[i - 1] < dn1.iloc[i - 1]:
            dn1.iloc[i] = min(dn_val, dn1.iloc[i - 1])
        else:
            dn1.iloc[i] = dn_val

        # === trend 更新 ===
        if trend[i - 1] == -1 and df['Close'].iloc[i] > dn1.iloc[i - 1]:
            trend[i] = 1
        elif trend[i - 1] == 1 and df['Close'].iloc[i] < up1.iloc[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]

        # === 保存上下轨 ===
        if trend[i] == 1:
            lower_band[i] = up1.iloc[i]
        else:
            upper_band[i] = dn1.iloc[i]

        # === 信号判定 ===
        if trend[i] == 1 and trend[i - 1] == -1:
            buy_signal[i] = True
        if trend[i] == -1 and trend[i - 1] == 1:
            sell_signal[i] = True

    df['Supertrend'] = trend
    df['UpperBand'] = upper_band
    df['LowerBand'] = lower_band
    df['BuySignal'] = buy_signal
    df['SellSignal'] = sell_signal
    return df
                               
def classify_latest_supertrend_tradingview(
    kline_df: pd.DataFrame,
    atr_period: int = 10,
    multiplier: float = 3.0,
    use_sma: bool = False
) -> dict:
    """
    输入: kline_df 列为 'high','low','close'，返回最新一根的超级趋势分类。
    输出: {trend_label, trend_label_cn, latest_close, upper_band, lower_band, buy_signal, sell_signal}
    """
    if not {'high', 'low', 'close'}.issubset(set(kline_df.columns)):
        return {"error": "kline_df 需要包含列: high, low, close"}

    df_hlc = pd.DataFrame({
        'High': kline_df['high'].astype(float),
        'Low': kline_df['low'].astype(float),
        'Close': kline_df['close'].astype(float)
    }, index=kline_df.index)

    # 计算 Supertrend
    st = supertrend_tradingview(df_hlc, atr_period=atr_period, multiplier=multiplier, use_sma=use_sma)
    latest = st.iloc[-1]

    label = 'Bullish' if latest['Supertrend'] == 1 else 'Bearish'
    label_cn = '多头' if latest['Supertrend'] == 1 else '空头'

    return {
        'trend_label': label,
        'trend_label_cn': label_cn,
        'latest_close': float(latest['Close']),
        'upper_band': None if np.isnan(latest['UpperBand']) else float(latest['UpperBand']),
        'lower_band': None if np.isnan(latest['LowerBand']) else float(latest['LowerBand']),
        'buy_signal': bool(latest['BuySignal']),
        'sell_signal': bool(latest['SellSignal'])
    }

