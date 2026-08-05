"""
K 线图组件 — 基于 pyqtgraph，叠加缠论结构（笔、中枢、买卖点）
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Optional

import pyqtgraph as pg
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPen, QBrush
from PyQt5.QtWidgets import QVBoxLayout, QWidget, QLabel

from config import (
    CHART_BI_COLOR, CHART_ZS_COLOR,
    CHART_BUY1_COLOR, CHART_BUY2_COLOR, CHART_BUY3_COLOR,
    CHART_SELL1_COLOR, CHART_SELL2_COLOR, CHART_SELL3_COLOR,
)
from ui.theme import palette

# ── 颜色常量 ──
C_UP = "#dc2626"    # 阳线红色（A 股习惯）
C_DOWN = "#16a34a"  # 阴线绿色
C_VOL = "#64748b"


class KlineWidget(QWidget):
    """K 线图 + 缠论结构叠加显示控件"""

    signal_clicked = pyqtSignal(dict)  # 点击信号时发送

    def __init__(self, parent=None):
        super().__init__(parent)

        # ── 绘图区 ──
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.showGrid(x=True, y=True, alpha=0.2)
        self.plot_widget.setLabel("left", "价格")
        self.plot_widget.setLabel("bottom", "日期")

        # ── K 线图形项 ──
        self.kline_item = None       # 存储 K 线图形
        self.vol_item = None         # 成交量
        self.bi_lines = []           # 笔的线条
        self.zs_rects = []           # 中枢矩形
        self.signal_markers = []     # 买卖点标记
        self.macd_curve = None       # MACD 曲线
        self.macd_hist_item = None   # MACD 柱

        # ── 布局 ──
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.plot_widget)

        # ── 数据 ──
        self._df_raw = None
        self._bi_list = []
        self._zhongshu_list = []
        self._signals = []

        # ── 日期轴文本 ──
        self._date_strings = []
        self._date_to_x = {}
        self.apply_theme(redraw=False)

    def apply_theme(self, redraw: bool = True):
        """Apply current light/dark theme to the chart surface."""
        p = palette()
        self.setStyleSheet(f"background-color: {p['chart_bg']};")
        self.plot_widget.setBackground(p["chart_bg"])
        for axis_name in ("left", "bottom"):
            axis = self.plot_widget.getAxis(axis_name)
            axis.setPen(pg.mkPen(p["border"]))
            axis.setTextPen(pg.mkPen(p["chart_text"]))
        self.plot_widget.showGrid(x=True, y=True, alpha=0.22)
        if redraw and self._df_raw is not None:
            self.plot_data(
                self._df_raw,
                self._bi_list,
                self._zhongshu_list,
                self._signals,
            )

    # ────────── 绘制主入口 ──────────

    def plot_data(self, df_raw: pd.DataFrame,
                  bi_list: List[Dict],
                  zhongshu_list: List[Dict],
                  signals: List[Dict],
                  show_macd: bool = False):
        """一次性绘制全部内容

        参数
        ----------
        df_raw : DataFrame, 含 date, open, close, high, low, vol
        bi_list : 笔列表
        zhongshu_list : 中枢列表
        signals : 买卖点列表
        show_macd : 是否显示 MACD
        """
        self._df_raw = df_raw
        self._bi_list = bi_list
        self._zhongshu_list = zhongshu_list
        self._signals = signals

        self.clear_plot()

        if df_raw is None or len(df_raw) < 3:
            p = palette()
            self.plot_widget.addItem(
                pg.TextItem("无数据", color=p["chart_text"],
                           anchor=(0.5, 0.5))
            )
            return

        n = len(df_raw)
        x = np.arange(n)

        # 日期标签
        self._date_strings = [str(d.date()) if hasattr(d, "date")
                              else str(d) for d in df_raw["date"]]
        self._date_to_x = {
            self._date_key(d): i for i, d in enumerate(df_raw["date"])
        }

        # ── 绘制 K 线 ──
        self._draw_candles(df_raw, x)

        # ── 绘制成交量 ──
        self._draw_volume(df_raw, x, n)

        # ── 绘制均线 ──
        self._draw_ma(df_raw, x)

        # ── 绘制笔 ──
        self._draw_bi(bi_list, x)

        # ── 绘制中枢 ──
        self._draw_zhongshu(zhongshu_list, x, df_raw)

        # ── 绘制买卖点 ──
        self._draw_signals(signals, df_raw, x)

        # ── 设置 X 轴 ──
        self.plot_widget.setLimits(xMin=-1, xMax=n + 1)
        self.plot_widget.getAxis("bottom").setTicks(
            [list(zip(x[::max(1, n // 10)], self._date_strings[::max(1, n // 10)]))]
        )

    def clear_plot(self):
        """清除全部图形"""
        self.plot_widget.clear()
        self.bi_lines.clear()
        self.zs_rects.clear()
        self.signal_markers.clear()
        self.kline_item = None
        self.vol_item = None
        self.macd_curve = None
        self.macd_hist_item = None

    def _date_key(self, value) -> str:
        """Normalize date-like values for raw K-line lookup."""
        if value is None:
            return ""
        try:
            return pd.Timestamp(value).date().isoformat()
        except Exception:
            text = str(value)
            return text[:10] if len(text) >= 10 else text

    def _clamp_x(self, idx) -> int:
        if self._df_raw is None or len(self._df_raw) == 0:
            return 0
        return max(0, min(int(idx), len(self._df_raw) - 1))

    def _bi_x(self, bi: Dict, side: str) -> int:
        """Return raw-chart x coordinate for a bi endpoint."""
        raw_key = "raw_start_index" if side == "start" else "raw_end_index"
        date_key = "start_date" if side == "start" else "end_date"
        fallback_key = "start_index" if side == "start" else "end_index"

        raw_index = bi.get(raw_key)
        if raw_index is not None and not pd.isna(raw_index):
            return self._clamp_x(raw_index)

        mapped = self._date_to_x.get(self._date_key(bi.get(date_key)))
        if mapped is not None:
            return mapped

        return self._clamp_x(bi.get(fallback_key, 0))

    # ────────── 内部绘制方法 ──────────

    def _draw_candles(self, df, x):
        """绘制 K 线"""
        opens = df["open"].values
        closes = df["close"].values
        highs = df["high"].values
        lows = df["low"].values

        # 使用 pyqtgraph 的 CandlestickItem（需自定义）
        # 构建每条 K 线的矩形
        for i in range(len(df)):
            o, c, h, l_ = opens[i], closes[i], highs[i], lows[i]
            color = C_UP if c >= o else C_DOWN
            pen = pg.mkPen(color=color, width=1)

            # 影线
            line = pg.PlotDataItem(
                [i, i], [l_, h],
                pen=pg.mkPen(color=color, width=1),
            )
            self.plot_widget.addItem(line)

            # 实体
            rect = pg.QtWidgets.QGraphicsRectItem(
                i - 0.3, min(o, c), 0.6, abs(c - o) or 0.01,
            )
            brush = QBrush(QColor(color))
            rect.setBrush(brush)
            rect.setPen(pen)
            self.plot_widget.addItem(rect)

    def _draw_volume(self, df, x, n):
        """绘制成交量柱（半透明，底部对齐）"""
        vols = df["vol"].values
        if vols.max() == 0:
            return
        # 归一化到价格范围的 1/3 高度
        price_range = df["high"].max() - df["low"].min()
        if price_range == 0:
            price_range = 1
        vol_scale = price_range * 0.3 / vols.max()
        base = df["low"].min() - price_range * 0.05

        for i in range(n):
            v = vols[i] * vol_scale
            if v < 0.001:
                continue
            rect = pg.QtWidgets.QGraphicsRectItem(
                i - 0.4, base, 0.8, v,
            )
            vol_color = QColor(palette()["muted"])
            vol_color.setAlpha(80)
            rect.setBrush(QBrush(vol_color))
            rect.setPen(pg.mkPen(None))
            self.plot_widget.addItem(rect)

    def _draw_ma(self, df, x):
        """绘制 5 日 / 10 日均线"""
        for period, color in [(5, "#d97706"), (10, "#7c3aed")]:
            ma = df["close"].rolling(period, min_periods=1).mean().values
            curve = pg.PlotDataItem(
                x, ma,
                pen=pg.mkPen(color=color, width=1, style=pg.QtCore.Qt.DashLine),
            )
            self.plot_widget.addItem(curve)

    def _draw_bi(self, bi_list, x_index_map):
        """绘制笔—连接线"""
        if not bi_list:
            return

        for bi in bi_list:
            si = self._bi_x(bi, "start")
            ei = self._bi_x(bi, "end")
            sp = bi["start_price"]
            ep = bi["end_price"]

            line = pg.PlotDataItem(
                [si, ei], [sp, ep],
                pen=pg.mkPen(color=CHART_BI_COLOR, width=2),
                symbol="o",
                symbolSize=4,
                symbolBrush=CHART_BI_COLOR,
            )
            self.plot_widget.addItem(line)
            self.bi_lines.append(line)

    def _draw_zhongshu(self, zs_list, x, df):
        """绘制中枢—半透明矩形"""
        if not zs_list:
            return

        for zs in zs_list:
            # 中枢在原始 K 线中的起止索引
            start_bi = self._bi_list[zs["start_bi_index"]] if zs["start_bi_index"] < len(self._bi_list) else None
            end_bi = self._bi_list[zs["end_bi_index"]] if zs["end_bi_index"] < len(self._bi_list) else None
            if start_bi is None or end_bi is None:
                continue

            x0 = self._bi_x(start_bi, "start")
            x1 = self._bi_x(end_bi, "end")
            if x1 < x0:
                x0, x1 = x1, x0
            y0 = zs["zs_low"]
            y1 = zs["zs_high"]

            rect = pg.QtWidgets.QGraphicsRectItem(
                x0, y0, max(1, x1 - x0), y1 - y0,
            )
            rect.setBrush(QBrush(QColor(0, 191, 255, 40)))  # 半透明
            rect.setPen(pg.mkPen(color=CHART_ZS_COLOR, width=1, style=pg.QtCore.Qt.DashLine))
            self.plot_widget.addItem(rect)
            self.zs_rects.append(rect)

    def _draw_signals(self, signals, df, x):
        """绘制买卖点标记"""
        if not signals:
            return

        for sig in signals:
            sig_type = sig["signal_type"]  # "buy" / "sell"
            level = sig["level"]
            price = sig["price"]

            # 找对应时间在 x 轴的位置
            idx = self._date_to_x.get(self._date_key(sig.get("date")))
            if idx is None:
                continue

            # 颜色
            if sig_type == "buy":
                color_map = {1: CHART_BUY1_COLOR, 2: CHART_BUY2_COLOR, 3: CHART_BUY3_COLOR}
                symbol = "▲"
                offset = -20
            else:
                color_map = {1: CHART_SELL1_COLOR, 2: CHART_SELL2_COLOR, 3: CHART_SELL3_COLOR}
                symbol = "▼"
                offset = 20

            color = color_map.get(level, palette()["chart_text"])
            label = f"{symbol} {['', '一', '二', '三'][level]}{['', '买', '卖'][1 if sig_type == 'buy' else 2]}"

            text = pg.TextItem(
                text=label,
                color=color,
                anchor=(0.5, 0.5),
            )
            text.setPos(idx, price)
            text.setFont(QFont("Microsoft YaHei", 8, QFont.Bold))
            self.plot_widget.addItem(text)
            self.signal_markers.append(text)
