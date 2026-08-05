"""
配置文件 — 缠论买卖点识别系统全局参数
"""
import os
import sys


PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# 离线数据保存在程序同级目录，打包后即 exe 所在目录。
APP_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else PROJECT_ROOT
OFFLINE_DATA_DIR = os.environ.get(
    "CHANSIGNAL_DATA_DIR",
    os.path.join(APP_DIR, "offline_data"),
)
KLINE_CACHE_DIR = os.path.join(OFFLINE_DATA_DIR, "kline")
STOCK_LIST_CACHE_PATH = os.path.join(OFFLINE_DATA_DIR, "stock_list.csv")

# ── pytdx 数据源（2024-2026 年实测可用） ──
TDX_IP = "119.6.200.40"
TDX_PORT = 7709
KLINE_COUNT = 500  # 每次获取的 K 线根数

# ── 缠论参数 ──
ENABLE_INCLUSION = True       # 是否进行 K 线包含处理
MIN_BI_LENGTH = 4             # 构成一笔的最少 K 线数（不含分型本身）
ZHONGSHU_TOLERANCE = 0.01     # 中枢区间重合容忍度（比例）
BECHI_INDICATOR = "macd"      # 背驰判断指标: "macd" | "rsi"

# ── 图表 ──
CHART_BG_COLOR = "#1e1e1e"
CHART_BI_COLOR = "#FFD700"      # 笔的颜色（金色）
CHART_ZS_COLOR = "#00BFFF"      # 中枢颜色（深天蓝）
CHART_BUY1_COLOR = "#FF0000"    # 一买（红色）
CHART_BUY2_COLOR = "#FF6600"    # 二买（橙色）
CHART_BUY3_COLOR = "#FFAA00"    # 三买（淡橙）
CHART_SELL1_COLOR = "#00FF00"   # 一卖（绿色）
CHART_SELL2_COLOR = "#00CC66"   # 二卖（青绿）
CHART_SELL3_COLOR = "#009900"   # 三卖（深绿）

# ── 周期映射 (category -> 名称) ──
PERIOD_MAP = {
    9: "日线",
    7: "周线",
    5: "30分钟",
    6: "60分钟",
}

PERIOD_OPTIONS = [
    ("日线", 9),
    ("60分钟", 6),
    ("30分钟", 5),
    ("周线", 7),
]
