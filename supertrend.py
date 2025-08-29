import pandas as pd
import numpy as np


def compute_atr(df: pd.DataFrame, period: int = 10, use_sma: bool = False) -> pd.Series:
    """
    计算 ATR(平均真实波幅)。输入 df 需包含列: 'High','Low','Close'
    """
    high = df['High']
    low = df['Low']
    close = df['Close']

    h_l = high - low
    h_c = (high - close.shift(1)).abs()
    l_c = (low - close.shift(1)).abs()
    tr = pd.concat([h_l, h_c, l_c], axis=1).max(axis=1)

    if use_sma:
        atr = tr.rolling(window=period, min_periods=period).mean()
    else:
        atr = tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    return atr


def supertrend(df: pd.DataFrame, atr_period: int = 20, multiplier: float = 5.0, use_sma: bool = False) -> pd.DataFrame:
    """
    计算超级趋势指标。输入 df 需包含列: 'High','Low','Close'
    输出列: 'Supertrend'(1/-1), 'UpperBand', 'LowerBand', 'Signal'(Bullish/Bearish)
    """
    df = df.copy()
    hl2 = (df['High'] + df['Low']) / 2.0
    atr = compute_atr(df, period=atr_period, use_sma=use_sma).fillna(0.0)

    n = len(df)
    trend = np.zeros(n, dtype=int)
    upper_band = np.full(n, np.nan)
    lower_band = np.full(n, np.nan)

    # 初始趋势视作多头
    trend[0] = 1

    for i in range(1, n):
        # 典型定义: 上轨 = HL2 + m*ATR，下轨 = HL2 - m*ATR
        upper = hl2.iloc[i] + multiplier * atr.iloc[i]
        lower = hl2.iloc[i] - multiplier * atr.iloc[i]

        if trend[i - 1] == 1:
            # 多头时更新下轨，若价格跌破则反转为空头
            lower_band[i] = max(lower, lower_band[i - 1] if not np.isnan(lower_band[i - 1]) else lower)
            if df['Close'].iloc[i] < lower_band[i]:
                trend[i] = -1
            else:
                trend[i] = 1
        else:
            # 空头时更新上轨，若价格突破则反转为多头
            upper_band[i] = min(upper, upper_band[i - 1] if not np.isnan(upper_band[i - 1]) else upper)
            if df['Close'].iloc[i] > upper_band[i]:
                trend[i] = 1
            else:
                trend[i] = -1

    df['Supertrend'] = trend
    df['UpperBand'] = upper_band
    df['LowerBand'] = lower_band
    df['Signal'] = np.where(df['Supertrend'] == 1, 'Bullish', 'Bearish')
    return df


def classify_latest_supertrend(
    kline_df: pd.DataFrame,
    atr_period: int = 20,
    multiplier: float = 5.0,
    use_sma: bool = False
) -> dict:
    """
    输入: kline_df 列为 'high','low','close'，返回最新一根的超级趋势分类。
    输出: {trend_label, trend_label_cn, latest_close, upper_band, lower_band}
    """
    if not {'high', 'low', 'close'}.issubset(set(kline_df.columns)):
        return {"error": "kline_df 需要包含列: high, low, close"}

    df_hlc = pd.DataFrame({
        'High': kline_df['high'].astype(float),
        'Low': kline_df['low'].astype(float),
        'Close': kline_df['close'].astype(float)
    }, index=kline_df.index)

    st = supertrend(df_hlc, atr_period=atr_period, multiplier=multiplier, use_sma=use_sma)
    latest = st.iloc[-1]
    label = str(latest['Signal'])
    label_cn = '多头' if label == 'Bullish' else '空头'

    return {
        'trend_label': label,
        'trend_label_cn': label_cn,
        'latest_close': float(latest['Close']),
        'upper_band': None if np.isnan(latest['UpperBand']) else float(latest['UpperBand']),
        'lower_band': None if np.isnan(latest['LowerBand']) else float(latest['LowerBand'])
    }


