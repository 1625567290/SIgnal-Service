import pandas as pd
import numpy as np
from ta.volatility import BollingerBands
from ta.momentum import RSIIndicator
import mplfinance as mpf  # 导入绘图库
import matplotlib
matplotlib.use('TkAgg')


def calculate_key_levels(df, rsi_period=14, rsi_threshold=2, boll_period=60):
    """
    输入: df = K线数据 (包含 ['time','open','high','low','close'])
    输出: 最近两个阻力位 + 两个支撑位 + 布林带数据
    """
    if len(df) < boll_period:
        return "数据量不足", "数据量不足", None

    close = df['close']

    # 1. 计算RSI (此函数中RSI的用法主要是为了演示，实际策略中可能需要调整)
    rsi = RSIIndicator(close, window=rsi_period).rsi()
    key_candidates = df.copy()

    # 2. 寻找局部极值点
    key_candidates['is_support'] = (df['low'] < df['low'].shift(1)) & (df['low'] < df['low'].shift(-1))
    key_candidates['is_resistance'] = (df['high'] > df['high'].shift(1)) & (df['high'] > df['high'].shift(-1))

    support_candidates = key_candidates[key_candidates['is_support']].copy()
    resistance_candidates = key_candidates[key_candidates['is_resistance']].copy()

    # 3. 计算布林带
    bb = BollingerBands(close, window=boll_period)
    upper_band = bb.bollinger_hband()
    lower_band = bb.bollinger_lband()

    # 将布林带的最新值也加入到候选列表中
    resistance = list(resistance_candidates['high'].values) + [upper_band.iloc[-1]]
    support = list(support_candidates['low'].values) + [lower_band.iloc[-1]]

    # 4. 合并相距<5美元的关键位（取平均）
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

    resistance = merge_levels(resistance)
    support = merge_levels(support)

    # 5. 只保留距离现价最近的2个阻力/支撑
    last_price = close.iloc[-1]
    final_resistance = sorted([r for r in resistance if r > last_price])
    final_support = sorted([s for s in support if s < last_price], reverse=True)

    # 为了绘图，我们返回布林带数据
    df_bb = pd.DataFrame({
        'upper': upper_band,
        'lower': lower_band
    })

    return final_resistance[:2], final_support[:2], df_bb


# ===============================================================
# ===== 1. 准备数据 (与之前相同) =====
# ===============================================================
# 创建一个模拟的DataFrame作为输入数据
# 为了让图表更清晰，我们生成一些更有趋势性的数据
np.random.seed(42)
data_size = 150
prices = 100 + np.random.randn(data_size).cumsum()
data = {
    'time': pd.to_datetime(pd.date_range('2023-01-01', periods=data_size)),
    'open': prices + np.random.uniform(-1, 1, data_size),
    'high': prices + np.random.uniform(0, 3, data_size),
    'low': prices + np.random.uniform(-3, 0, data_size),
    'close': prices
}
df_test = pd.DataFrame(data)
# 为了绘图，必须将时间列设置为索引
df_test.set_index('time', inplace=True)

# 构造一些明显的高低点
df_test.loc[df_test.index[30], 'high'] = df_test['high'].max() + 5  # 明显高点 -> 阻力
df_test.loc[df_test.index[90], 'low'] = df_test['low'].min() - 5  # 明显低点 -> 支撑

# ===============================================================
# ===== 2. 调用函数获取结果 =====
# ===============================================================
resistance_levels, support_levels, bollinger_bands = calculate_key_levels(df_test)

# 打印文本结果
print("=== 关键水平位计算结果 ===")
last_price = df_test['close'].iloc[-1]
print(f"最新的收盘价: {last_price:.2f}")
print(f"计算出的阻力位: {[round(r, 2) for r in resistance_levels]}")
print(f"计算出的支撑位: {[round(s, 2) for s in support_levels]}")

# ===============================================================
# ===== 3. 使用mplfinance绘图 =====
# ===============================================================

# 准备要绘制的水平线和颜色
hlines = resistance_levels + support_levels
colors = ['red'] * len(resistance_levels) + ['green'] * len(support_levels)
linestyles = '--'  # 设置为虚线

# 准备布林带的附加图
# mplfinance需要一个包含要叠加的线的DataFrame列表
ap = [
    mpf.make_addplot(bollinger_bands['upper'], color='cyan', width=0.7),
    mpf.make_addplot(bollinger_bands['lower'], color='cyan', width=0.7)
]

# 绘制图表
mpf.plot(df_test,  # K线数据
         type='candle',  # 图表类型：蜡烛图
         style='yahoo',  # 图表风格
         title='Candlestick Chart with Support & Resistance Levels',
         ylabel='Price ($)',
         figratio=(16, 8),  # 图像宽高比
         hlines=dict(hlines=hlines, colors=colors, linestyle=linestyles, linewidths=1.2),  # 添加水平线
         addplot=ap,  # 添加布林带
         volume=False)  # 不显示成交量图