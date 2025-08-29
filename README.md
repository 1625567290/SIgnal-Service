# SignalService - 交易信号分析系统

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.68+-green.svg)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📊 项目简介

SignalService 是一个专业的**金融交易信号检测与分析系统**，集成了多种技术分析工具，为交易者提供全面的市场分析解决方案。

### 核心功能

- 🔍 **智能信号识别**: 自动检测K线分型、孕线突破等经典形态
- 📈 **实时图表展示**: 基于 LightweightCharts 的专业K线图表
- ⚖️ **风险管理**: "以损定仓"策略，科学计算仓位大小
- 📊 **趋势分析**: 五分类趋势雷达（看多/看空/振荡等）
- 🎯 **关键位识别**: 自动计算支撑阻力位和布林带指标
- 📝 **智能报告**: 自动生成 Markdown 格式的分析报告

## 🏗️ 系统架构

```
SignalService/
├── main.py                     # FastAPI 主服务器
├── kline_signal_detector.py    # K线信号检测引擎
├── risk_calculator.py          # 风险管理模块
├── index.html                  # 前端界面
├── supertrend.py               # 超级趋势分析模块（替代原TLR趋势雷达）
├── 全斗焕支撑阻力位计算.py      # 支撑阻力位计算工具
└── README.md                   # 项目文档
```

## 🚀 快速开始

### 环境要求

- Python 3.8+
- pip 包管理器

### 安装依赖

```bash
pip install fastapi uvicorn pandas numpy ta mplfinance matplotlib
```

### 启动服务

```bash
python main.py
```

服务将在 `http://localhost:8000` 启动

### 访问界面

**主分析界面：** 在浏览器中打开 `index.html` 文件，即可看到交易分析界面。

**API演示中心：** 在浏览器中打开 `api_demo.html` 文件，可以测试所有API接口功能。

## 📖 使用说明

### API 接口

SignalService 提供三个核心分析接口：

#### 1. POST `/api/kline-analysis` - K线信号分析

接收真实K线数据进行分析，返回：
- 检测到的交易信号
- 风险管理建议  
- 分析报告

**请求参数：**
```json
{
  "kline_data": [
    {
      "timestamp": "2024-01-15T10:00:00",
      "open": 100.0,
      "high": 101.5,
      "low": 99.5,
      "close": 101.0,
      "volume": 1000
    }
  ],
  "account_equity": 100000.0,
  "risk_ratio": 0.02,
  "instrument_name": "EURUSD",
  "value_per_point": 10.0
}
```

**响应示例：**
```json
{
  "kline_data": [...],
  "signals": [
    {
      "signal_type": "底分型1",
      "score": 8.5,
      "time": "2024-01-15T10:30:00",
      "risk_module": {
        "position_size_lots": 2.5,
        "entry_price": 100.25,
        "stop_loss_price": 99.50,
        "take_profit_price": 101.00
      }
    }
  ],
  "analysis_report": "### TTPS 交易分析报告\n..."
}
```

#### 2. POST `/api/trend-radar` - 超级趋势分析（替代原TLR）

接收K线数据（需包含高/低/收）进行超级趋势分析，返回：
- 趋势分类（二选一）：Bullish(多头) 或 Bearish(空头)
- 最新收盘价、上轨/下轨（若可用）
- 分析报告

**请求参数：**
```json
{
  "kline_data": [...],
  "atr_period": 10,
  "multiplier": 3.0,
  "use_sma": false
}
```

**响应示例：**
```json
{
  "trend_label": "Bullish",
  "trend_label_cn": "明确看多",
  "upper_band": 101.23,
  "lower_band": 98.45,
  "latest_close": 100.52,
  "atr_period": 10,
  "multiplier": 3.0,
  "analysis_report": "### 超级趋势分析报告\n...",
  "timestamp": "2024-01-15T10:30:00"
}
```

#### 3. POST `/api/support-resistance` - 支撑阻力位分析

接收K线数据计算关键价位，返回：
- 支撑阻力位数组
- 布林带指标
- 当前价格
- 交易策略建议

**请求参数：**
```json
{
  "kline_data": [...],
  "bb_period": 60
}
```

**响应示例：**
```json
{
  "current_price": 102.45,
  "resistance_levels": [105.20, 107.80],
  "support_levels": [99.60, 97.30],
  "bollinger_upper": 104.50,
  "bollinger_middle": 101.25,
  "bollinger_lower": 98.00,
  "analysis_report": "### 支撑阻力位分析报告\n...",
  "timestamp": "2024-01-15T10:30:00"
}
```

### 信号类型说明

| 信号类型 | 描述 | 交易方向 |
|---------|------|----------|
| 顶分型 | 三根K线形成的反转形态，中间K线为最高点 | 做空 |
| 底分型 | 三根K线形成的反转形态，中间K线为最低点 | 做多 |
| 孕线上破 | 母子线形态向上突破 | 做多 |
| 孕线下破 | 母子线形态向下突破 | 做空 |

### 风险管理参数

系统默认配置：
- **账户资金**: $100,000
- **单笔风险比例**: 5%
- **盈亏比**: 1:1
- **每点价值**: $10（模拟黄金）

## 🛠️ 扩展工具

### 超级趋势分析

```bash
python -c "import pandas as pd; from supertrend import classify_latest_supertrend; print('OK')"
```

输入要求：DataFrame 列包含 `high`、`low`、`close`。输出分类 `Bullish` / `Bearish`。

### 支撑阻力位计算

```bash
python "全斗焕(支撑位阻力位布林带计算）.py"
```

功能特色：
- 基于局部极值点识别关键位
- 集成布林带指标
- 自动合并相近价位
- 可视化图表输出

## 🔧 配置说明

### 信号检测参数

在 `kline_signal_detector.py` 中可调整：

```python
# ATR 周期
period_atr = 20

# 分型识别的左右窗口大小
left_window = 1
right_window = 1

# 孕线突破的最大搜索范围
max_breakout_bars = 3
```

### 风险管理参数

在 `main.py` 中可调整：

```python
user_inputs = {
    "account_equity": 100000.0,  # 账户资金
    "risk_ratio": 0.05           # 风险比例 (5%)
}

instrument_properties = {
    "name": "模拟黄金",
    "value_per_point": 10.0      # 每点价值
}
```

## 📊 算法说明

### 分型识别算法

基于经典的三K线分型理论：
1. 检测局部极值点（高点/低点）
2. 验证中间K线的优势地位
3. 基于ATR计算信号质量评分
4. 过滤低质量信号

### 风险计算公式

```
仓位大小 = (账户资金 × 风险比例) / (止损距离 × 每点价值)
```

这确保了无论止损距离如何变化，每笔交易的最大亏损都控制在预设范围内。

### 超级趋势算法说明

基于 ATR 的趋势跟踪：
- 计算 HL2 与 ATR，构建上轨/下轨
- 多头：价格位于下轨之上；若跌破下轨则翻转为空头
- 空头：价格位于上轨之下；若突破上轨则翻转为多头

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

### 开发环境设置

```bash
git clone <repository-url>
cd SignalService
pip install -r requirements.txt  # 需要创建此文件
```

### 代码规范

- 使用 PEP 8 编码规范
- 添加适当的注释和文档字符串
- 确保新功能有相应的测试

## 📄 许可证

本项目采用 MIT 许可证。详见 [LICENSE](LICENSE) 文件。

## 🆘 常见问题

### Q: 为什么看不到图表？
A: 请确保浏览器可以访问外部CDN资源（LightweightCharts库），或考虑下载到本地。

### Q: 如何修改交易品种参数？
A: 在 `main.py` 中的 `instrument_properties` 字典中修改 `value_per_point` 值。

### Q: 信号质量评分如何理解？
A: 评分范围1-10分，基于ATR、实体比例等因素。7分以上为较高质量信号。

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交 GitHub Issue
- 发送邮件至 [your-email@example.com]

---

**⚠️ 免责声明**: 本系统仅供学习和研究使用，不构成投资建议。实际交易请谨慎决策，风险自负。
