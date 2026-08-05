"""
主窗口 — 基于 PyQt-Fluent-Widgets 的 FluentWindow
"""
import os
import sys
import traceback
from typing import Optional

import pandas as pd
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QColor, QBrush, QIcon
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QVBoxLayout, QWidget, QLabel,
    QHeaderView, QTableWidgetItem, QProgressBar,
)

# ═══ Fluent-Widgets ═══
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon,
    SearchLineEdit, ComboBox, PushButton, PrimaryPushButton,
    InfoBar, StateToolTip,
    SettingCard, SpinBox, DoubleSpinBox, LineEdit,
    ScrollArea, TableWidget, qconfig,
)

# ═══ 项目模块 ═══
from config import (
    PERIOD_OPTIONS, TDX_IP, TDX_PORT,
    MIN_BI_LENGTH, ZHONGSHU_TOLERANCE,
    OFFLINE_DATA_DIR,
)
from data.data_fetcher import DataFetcher
from engine.chan_engine import ChanEngine
from engine.scanner import build_scan_result, extract_recent_signals
from ui.kline_widget import KlineWidget
from ui.signal_table import SignalTableWidget
from ui.theme import palette, table_item_background


# ══════════════════════════════════════════
#  后台工作线程
# ══════════════════════════════════════════

class WorkThread(QThread):
    """后台工作线程：获取数据 + 缠论计算，避免卡 UI"""

    # 信号: (状态文本, 进度百分比)
    progress_updated = pyqtSignal(str, int)
    # 信号: (成功标志, 错误文本)
    work_finished = pyqtSignal(bool, str)
    # 信号: 返回数据
    result_ready = pyqtSignal(object, object, object, object, object)
    # data_fetcher, df_raw, bi_list, zhongshu_list, signals

    def __init__(self, fetcher: DataFetcher, code: str,
                 category: int = 9, params: dict = None,
                 force_download: bool = False):
        super().__init__()
        self.fetcher = fetcher
        self.code = code
        self.category = category
        self.params = params or {}
        self.force_download = force_download
        self._engine = ChanEngine()

    def run(self):
        """线程主函数"""
        try:
            self.progress_updated.emit("正在连接数据服务器...", 10)

            # 1. 获取数据
            if not self.fetcher.connected:
                ok = self.fetcher.connect()
                if not ok and self.force_download:
                    self.work_finished.emit(False, "无法连接通达信服务器，请检查网络")
                    return
                if not ok:
                    self.progress_updated.emit("网络不可用，正在尝试读取离线数据...", 20)

            self.progress_updated.emit(f"正在获取 {self.code} K线数据...", 30)
            df_raw = self.fetcher.get_kline(
                self.code, start=0, count=600,
                category=self.category,
                force_download=self.force_download,
            )

            if df_raw is None or len(df_raw) < 10:
                self.work_finished.emit(False,
                    f"数据不足（{len(df_raw) if df_raw is not None else 0} 条），"
                    f"请检查股票代码 {self.code}")
                return

            self.progress_updated.emit("正在计算缠论分解...", 60)

            # 2. 缠论计算
            self._engine.set_data(df_raw)
            if self.params.get("min_bi_length"):
                self._engine.min_bi_length = self.params["min_bi_length"]
            if self.params.get("zs_tolerance"):
                self._engine.zs_tolerance = self.params["zs_tolerance"]
            self._engine.run()

            self.progress_updated.emit("计算完成", 100)

            # 3. 发送结果
            self.result_ready.emit(
                df_raw,
                self._engine.bi_list,
                self._engine.zhongshu_list,
                self._engine.signals,
                self._engine,
            )
            self.work_finished.emit(True, "")

        except Exception as e:
            traceback.print_exc()
            self.work_finished.emit(False, f"执行出错: {str(e)}")


class MarketScanThread(QThread):
    """后台全市场扫描线程。"""

    progress_updated = pyqtSignal(str, int, int, int, int)
    # text, percent, scanned, total, found
    result_found = pyqtSignal(dict)
    scan_finished = pyqtSignal(bool, str, object)
    # success, message, results

    def __init__(self, ip: str, port: int, category: int,
                 params: dict = None, recent_bars: int = 5,
                 bar_count: int = 500, max_stocks: int = 0):
        super().__init__()
        self.ip = ip
        self.port = port
        self.category = category
        self.params = params or {}
        self.recent_bars = recent_bars
        self.bar_count = bar_count
        self.max_stocks = max_stocks
        self._stop_requested = False

    def stop(self):
        self._stop_requested = True

    def run(self):
        fetcher = DataFetcher(self.ip, self.port)
        results = []
        scanned = 0
        failed = 0

        try:
            self.progress_updated.emit("正在连接数据服务器...", 2, 0, 0, 0)
            connected = fetcher.connect()
            if not connected:
                self.progress_updated.emit("网络不可用，正在尝试读取离线股票列表...", 3, 0, 0, 0)

            self.progress_updated.emit("正在获取股票列表...", 5, 0, 0, 0)
            stocks = fetcher.get_stock_list(stock_only=True, use_cache=True)
            if stocks is None or stocks.empty:
                self.scan_finished.emit(False, "未获取到可扫描股票列表", results)
                return

            if self.max_stocks and self.max_stocks > 0:
                stocks = stocks.head(self.max_stocks).copy()

            total = len(stocks)
            self.progress_updated.emit(f"股票列表就绪，共 {total} 只", 8, 0, total, 0)

            for _, stock in stocks.iterrows():
                if self._stop_requested:
                    self.scan_finished.emit(True, "扫描已停止", results)
                    return

                scanned += 1
                code = str(stock.get("code", "")).zfill(6)
                name = stock.get("name", "")

                try:
                    df_raw = fetcher.get_kline(
                        code, start=0, count=self.bar_count,
                        category=self.category,
                    )
                    if df_raw is None or len(df_raw) < 30:
                        continue

                    engine = ChanEngine(df_raw)
                    if self.params.get("min_bi_length"):
                        engine.min_bi_length = self.params["min_bi_length"]
                    if self.params.get("zs_tolerance"):
                        engine.zs_tolerance = self.params["zs_tolerance"]
                    engine.run()

                    recent_signals = extract_recent_signals(
                        engine.signals, df_raw, self.recent_bars,
                    )
                    for signal in recent_signals:
                        row = build_scan_result(stock.to_dict(), signal,
                                                df_raw, self.category)
                        results.append(row)
                        self.result_found.emit(row)
                except Exception:
                    failed += 1

                if total:
                    percent = 8 + int(scanned / total * 92)
                else:
                    percent = 100

                if scanned == 1 or scanned % 10 == 0 or results:
                    self.progress_updated.emit(
                        f"正在扫描 {code} {name}", percent,
                        scanned, total, len(results),
                    )

            message = f"扫描完成，发现 {len(results)} 条近期信号"
            if failed:
                message += f"，{failed} 只股票跳过"
            self.scan_finished.emit(True, message, results)

        except Exception as e:
            traceback.print_exc()
            self.scan_finished.emit(False, f"扫描出错: {str(e)}", results)
        finally:
            fetcher.disconnect()


# ══════════════════════════════════════════
#  设置面板（独立组件）
# ══════════════════════════════════════════

class SettingsWidget(QWidget):
    """参数设置面板"""

    params_changed = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("settingsWidget")

        scroll = ScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")

        self.scroll_widget = QWidget()
        scroll.setWidget(self.scroll_widget)

        layout = QVBoxLayout(self.scroll_widget)
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)

        # ── K线参数 ──
        self._add_bi_length_card(layout)
        self._add_zs_tolerance_card(layout)

        # ── 数据源 ──
        self._add_ip_card(layout)
        self._add_port_card(layout)

        # ── 保存按钮 ──
        self.save_btn = PrimaryPushButton("保存设置并重新计算", self.scroll_widget)
        self.save_btn.clicked.connect(self._emit_params)
        self.save_btn.setMinimumHeight(40)
        layout.addWidget(self.save_btn)
        layout.addStretch()

        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _add_bi_length_card(self, layout):
        """最小笔长度设置卡"""
        from PyQt5.QtCore import Qt
        from qfluentwidgets import SettingCard
        card = SettingCard(FluentIcon.ZOOM, "最小笔长度",
                           "一笔最少跨越的K线数（默认4）", self.scroll_widget)
        self.min_bi_spin = SpinBox(self.scroll_widget)
        self.min_bi_spin.setRange(2, 20)
        self.min_bi_spin.setValue(MIN_BI_LENGTH)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(self.min_bi_spin, 0, Qt.AlignRight)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)

    def _add_zs_tolerance_card(self, layout):
        """中枢容忍度设置卡"""
        from PyQt5.QtCore import Qt
        from qfluentwidgets import SettingCard
        card = SettingCard(FluentIcon.ALIGNMENT, "中枢容忍度",
                           "中枢区间重叠容忍比例（默认0.01）", self.scroll_widget)
        self.zs_tol_spin = DoubleSpinBox(self.scroll_widget)
        self.zs_tol_spin.setRange(0.001, 0.1)
        self.zs_tol_spin.setSingleStep(0.001)
        self.zs_tol_spin.setValue(ZHONGSHU_TOLERANCE)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(self.zs_tol_spin, 0, Qt.AlignRight)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)

    def _add_ip_card(self, layout):
        """服务器 IP 设置卡"""
        from PyQt5.QtCore import Qt
        from qfluentwidgets import SettingCard
        card = SettingCard(FluentIcon.CLOUD, "服务器IP",
                           "通达信数据服务器地址", self.scroll_widget)
        self.ip_edit = LineEdit(self.scroll_widget)
        self.ip_edit.setText(TDX_IP)
        self.ip_edit.setMinimumWidth(160)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(self.ip_edit, 0, Qt.AlignRight)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)

    def _add_port_card(self, layout):
        """端口设置卡"""
        from PyQt5.QtCore import Qt
        from qfluentwidgets import SettingCard
        card = SettingCard(FluentIcon.FINGERPRINT, "端口",
                           "服务器端口", self.scroll_widget)
        self.port_spin = SpinBox(self.scroll_widget)
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(TDX_PORT)
        card.hBoxLayout.addStretch(1)
        card.hBoxLayout.addWidget(self.port_spin, 0, Qt.AlignRight)
        card.hBoxLayout.addSpacing(16)
        layout.addWidget(card)

    def _emit_params(self):
        """发射参数变更信号"""
        params = {
            "min_bi_length": self.min_bi_spin.value(),
            "zs_tolerance": self.zs_tol_spin.value(),
            "ip": self.ip_edit.text().strip(),
            "port": self.port_spin.value(),
        }
        self.params_changed.emit(params)

    def get_params(self) -> dict:
        return {
            "min_bi_length": self.min_bi_spin.value(),
            "zs_tolerance": self.zs_tol_spin.value(),
        }


class MarketScanWidget(QWidget):
    """全市场买卖点扫描页面。"""

    scan_requested = pyqtSignal(dict)
    stop_requested = pyqtSignal()
    open_stock_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("marketScanWidget")
        self._result_count = 0
        self._all_results = []
        self._last_scanned = 0
        self._last_total = 0
        self._last_found = 0

        self.title_label = QLabel("全市场买卖点扫描")
        self.title_label.setObjectName("pageTitle")

        self.period_combo = ComboBox(self)
        self.period_combo.setMinimumWidth(100)
        for name, _ in PERIOD_OPTIONS:
            self.period_combo.addItem(name)
        self.period_combo.setCurrentIndex(0)

        self.recent_spin = SpinBox(self)
        self.recent_spin.setRange(1, 60)
        self.recent_spin.setValue(5)
        self.recent_spin.setSuffix(" 根")

        self.bar_count_spin = SpinBox(self)
        self.bar_count_spin.setRange(120, 800)
        self.bar_count_spin.setSingleStep(20)
        self.bar_count_spin.setValue(500)
        self.bar_count_spin.setSuffix(" 根")

        self.limit_spin = SpinBox(self)
        self.limit_spin.setRange(0, 10000)
        self.limit_spin.setValue(0)
        self.limit_spin.setSpecialValueText("全部")

        self.direction_combo = ComboBox(self)
        self.direction_combo.addItems(["全部", "买点", "卖点"])
        self.direction_combo.setCurrentIndex(0)
        self.direction_combo.currentIndexChanged.connect(self.apply_filter)

        self.level_combo = ComboBox(self)
        self.level_combo.addItems(["全部", "一类", "二类", "三类"])
        self.level_combo.setCurrentIndex(0)
        self.level_combo.currentIndexChanged.connect(self.apply_filter)

        self.start_btn = PrimaryPushButton(FluentIcon.PLAY, "开始扫描")
        self.start_btn.clicked.connect(self._emit_scan)

        self.stop_btn = PushButton(FluentIcon.CANCEL, "停止")
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        self.stop_btn.setEnabled(False)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(10)
        controls.addWidget(self._control("周期", self.period_combo))
        controls.addWidget(self._control("近期窗口", self.recent_spin))
        controls.addWidget(self._control("K线数量", self.bar_count_spin))
        controls.addWidget(self._control("样本数", self.limit_spin))
        controls.addWidget(self._control("方向", self.direction_combo))
        controls.addWidget(self._control("级别", self.level_combo))
        controls.addStretch(1)
        controls.addWidget(self.start_btn)
        controls.addWidget(self.stop_btn)

        self.scan_status_label = QLabel("就绪")
        self.scan_status_label.setObjectName("mutedLabel")
        self.scan_count_label = QLabel("已扫 0 / 0    信号 0")
        self.scan_count_label.setObjectName("metricLabel")

        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.addWidget(self.scan_status_label)
        status_layout.addStretch(1)
        status_layout.addWidget(self.scan_count_label)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setObjectName("scanProgress")

        self.table = TableWidget(self)
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(4)
        self.table.setWordWrap(False)
        self.table.itemDoubleClicked.connect(self._on_item_double_clicked)

        self._columns = [
            "代码", "名称", "周期", "信号", "时间", "价格",
            "最新价", "涨跌幅", "可信度", "说明",
        ]
        self.table.setColumnCount(len(self._columns))
        self.table.setHorizontalHeaderLabels(self._columns)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        for col in (0, 1, 2, 3, 4, 5, 6, 7, 8):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)

        self.empty_label = QLabel("暂无扫描结果")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setObjectName("emptyLabel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(self.title_label)
        layout.addLayout(controls)
        layout.addLayout(status_layout)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty_label)

    def apply_theme(self):
        """Apply current theme to visible result rows."""
        for row in range(self.table.rowCount()):
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item:
                    item.setBackground(QBrush(QColor(table_item_background(row))))

    def _control(self, title: str, widget: QWidget) -> QWidget:
        box = QWidget(self)
        box.setObjectName("controlGroup")
        label = QLabel(title, box)
        label.setObjectName("controlLabel")
        layout = QHBoxLayout(box)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)
        layout.addWidget(label)
        layout.addWidget(widget)
        return box

    def _emit_scan(self):
        period_index = self.period_combo.currentIndex()
        options = {
            "category": PERIOD_OPTIONS[period_index][1],
            "recent_bars": self.recent_spin.value(),
            "bar_count": self.bar_count_spin.value(),
            "max_stocks": self.limit_spin.value(),
        }
        self.prepare_scan()
        self.scan_requested.emit(options)

    def prepare_scan(self):
        self._result_count = 0
        self._all_results = []
        self._last_scanned = 0
        self._last_total = 0
        self._last_found = 0
        self.table.setRowCount(0)
        self.empty_label.show()
        self.progress_bar.setValue(0)
        self.scan_status_label.setText("准备扫描")
        self.scan_count_label.setText("已扫 0 / 0    信号 0")
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def set_progress(self, text: str, percent: int,
                     scanned: int, total: int, found: int):
        self._last_scanned = scanned
        self._last_total = total
        self._last_found = found
        self.progress_bar.setValue(max(0, min(100, percent)))
        self.scan_status_label.setText(text)
        self._update_count_label()

    def add_result(self, result: dict):
        self._all_results.append(result)
        if not self._matches_filter(result):
            self._update_empty_state()
            self._update_count_label()
            return
        self._append_result_row(result)
        self._update_empty_state()
        self._update_count_label()

    def apply_filter(self):
        """Rebuild visible table rows from all scanned results."""
        self.table.setRowCount(0)
        self._result_count = 0
        for result in self._all_results:
            if self._matches_filter(result):
                self._append_result_row(result)
        self._update_empty_state()
        self._update_count_label()

    def _matches_filter(self, result: dict) -> bool:
        direction = self.direction_combo.currentIndex()
        level = self.level_combo.currentIndex()
        signal_type = result.get("signal_type")

        if direction == 1 and signal_type != "buy":
            return False
        if direction == 2 and signal_type != "sell":
            return False
        if level > 0 and int(result.get("level", 0) or 0) != level:
            return False
        return True

    def _append_result_row(self, result: dict):
        row = self.table.rowCount()
        self.table.setRowCount(row + 1)
        self._result_count += 1

        values = [
            result.get("code", ""),
            result.get("name", ""),
            result.get("period", ""),
            result.get("signal", ""),
            result.get("date", ""),
            f"{result.get('price', 0):.2f}",
            f"{result.get('latest_close', 0):.2f}",
            f"{result.get('change_pct', 0):+.2f}%",
            f"{result.get('confidence', 0) * 100:.0f}%",
            result.get("description", ""),
        ]

        for col, value in enumerate(values):
            item = self._set_item(row, col, value, center=col not in (1, 9))
            if col == 3:
                color = QColor("#dc2626") if result.get("signal_type") == "buy" else QColor("#16a34a")
                item.setForeground(QBrush(color))
            elif col == 7:
                pct = result.get("change_pct", 0)
                item.setForeground(QBrush(QColor("#dc2626" if pct >= 0 else "#16a34a")))
            elif col == 8:
                confidence = result.get("confidence", 0)
                if confidence >= 0.8:
                    item.setForeground(QBrush(QColor("#16a34a")))
                elif confidence >= 0.6:
                    item.setForeground(QBrush(QColor("#eab308")))
                else:
                    item.setForeground(QBrush(QColor("#f97316")))

    def finish_scan(self, success: bool, message: str):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if success and self.progress_bar.value() < 100:
            self.progress_bar.setValue(100)
        self.scan_status_label.setText(message)
        self._update_empty_state()
        self._update_count_label()

    def _set_item(self, row: int, col: int, text: str,
                  center: bool = False) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if center:
            item.setTextAlignment(Qt.AlignCenter)
        item.setBackground(QBrush(QColor(table_item_background(row))))
        self.table.setItem(row, col, item)
        return item

    def _update_empty_state(self):
        self.empty_label.setVisible(self.table.rowCount() == 0)

    def _update_count_label(self):
        visible = self.table.rowCount()
        self.scan_count_label.setText(
            f"已扫 {self._last_scanned} / {self._last_total}    "
            f"信号 {self._last_found}    显示 {visible}"
        )

    def _on_item_double_clicked(self, item):
        code_item = self.table.item(item.row(), 0)
        if code_item:
            self.open_stock_requested.emit(code_item.text())


# ══════════════════════════════════════════
#  主窗口
# ══════════════════════════════════════════

class MainWindow(FluentWindow):
    """缠讯 — 缠论买卖点识别系统主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("缠讯 ChanSignal — 缠论买卖点识别系统")
        icon_path = self._asset_path("resources", "icons", "chansignal.ico")
        if os.path.isfile(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(1400, 900)
        self.setMinimumSize(1180, 760)

        # ── 数据层 ──
        self.fetcher = DataFetcher()
        self._connected = False

        # ── 工作线程 ──
        self._worker: Optional[WorkThread] = None
        self._scanner: Optional[MarketScanThread] = None

        # ── 创建界面 ──
        self._setup_ui()
        self._apply_app_theme()
        qconfig.themeChangedFinished.connect(self._apply_app_theme)

        # ── 初始化连接 ──
        QTimer.singleShot(100, self._init_connect)

    @staticmethod
    def _asset_path(*parts) -> str:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(__file__)))
        return os.path.join(base, *parts)

    def _apply_app_theme(self, *_):
        """Apply current system/light/dark theme to all custom widgets."""
        self._apply_professional_style()
        if self.status_label.styleSheet():
            self.status_label.setStyleSheet(
                f"color: {palette()['error']}; padding: 4px 8px;"
            )
        self.kline_widget.apply_theme()
        self.signal_table.apply_theme()
        self.scan_widget.apply_theme()

    def _apply_professional_style(self):
        """统一桌面端主题风格。"""
        p = palette()
        self.setStyleSheet(f"""
            QWidget {{
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
                font-size: 13px;
                color: {p['text']};
            }}
            #klinePage, #signalPage, #marketScanWidget, #settingsWidget {{
                background-color: {p['window']};
            }}
            #analysisToolbar {{
                background-color: {p['surface']};
                border-bottom: 1px solid {p['border']};
            }}
            #statusLabel, #mutedLabel {{
                color: {p['muted']};
                padding: 4px 8px;
            }}
            #metricLabel {{
                color: {p['text']};
                font-weight: 600;
                padding: 4px 8px;
            }}
            #pageTitle {{
                color: {p['title']};
                font-size: 18px;
                font-weight: 700;
                padding: 2px 0 4px 0;
            }}
            #controlGroup {{
                background-color: {p['control']};
                border: 1px solid {p['border']};
                border-radius: 6px;
            }}
            #controlLabel {{
                color: {p['muted']};
                font-size: 12px;
                font-weight: 600;
            }}
            #emptyLabel {{
                color: {p['empty']};
                font-size: 14px;
                padding: 18px;
            }}
            #scanProgress {{
                min-height: 6px;
                max-height: 6px;
                border: none;
                border-radius: 3px;
                background-color: {p['progress_bg']};
            }}
            #scanProgress::chunk {{
                border-radius: 3px;
                background-color: {p['primary']};
            }}
            QTableWidget {{
                gridline-color: {p['grid']};
                background-color: {p['table']};
                alternate-background-color: {p['table_alt']};
                selection-background-color: {p['selection']};
                selection-color: {p['text']};
            }}
            QHeaderView::section {{
                background-color: {p['header']};
                color: {p['text']};
                border: 0;
                border-right: 1px solid {p['border']};
                padding: 6px 8px;
                font-weight: 600;
            }}
            QToolTip {{
                background-color: {p['surface_alt']};
                color: {p['text']};
                border: 1px solid {p['border']};
                padding: 4px;
            }}
        """)

    # ────────── UI 构建 ──────────

    def _setup_ui(self):
        """构建界面组件和导航"""

        # ── 导航控件（侧边栏顶部） ──
        self.search_box = SearchLineEdit(self)
        self.search_box.setPlaceholderText("输入股票代码，如 000001")
        self.search_box.setMinimumWidth(160)
        self.search_box.returnPressed.connect(self._on_search)

        self.period_combo = ComboBox(self)
        self.period_combo.setMinimumWidth(100)
        for name, _ in PERIOD_OPTIONS:
            self.period_combo.addItem(name)
        self.period_combo.setCurrentIndex(0)  # 日线

        self.search_btn = PushButton(FluentIcon.SEARCH, "查询")
        self.search_btn.clicked.connect(self._on_search)

        self.refresh_btn = PushButton(FluentIcon.SYNC, "刷新")
        self.refresh_btn.clicked.connect(self._on_refresh)

        # ── 状态标签 ──
        self.status_label = QLabel("就绪 | 未连接 | 离线数据已启用")
        self.status_label.setToolTip(OFFLINE_DATA_DIR)
        self.status_label.setObjectName("statusLabel")
        self.status_label.setMaximumHeight(30)

        # ── 导航栏布局 ──
        nav_layout = QHBoxLayout()
        nav_layout.setContentsMargins(10, 5, 10, 5)
        nav_layout.setSpacing(8)
        nav_layout.addWidget(self.search_box)
        nav_layout.addWidget(self.period_combo)
        nav_layout.addWidget(self.search_btn)
        nav_layout.addWidget(self.refresh_btn)
        nav_layout.addWidget(self.status_label)
        nav_layout.addStretch()

        nav_widget = QWidget()
        nav_widget.setObjectName("analysisToolbar")
        nav_widget.setLayout(nav_layout)

        # ── 子页面 ──

        # 1. K线图页面
        self.kline_page = QWidget()
        self.kline_page.setObjectName("klinePage")
        self.kline_layout = QVBoxLayout(self.kline_page)
        self.kline_layout.setContentsMargins(0, 0, 0, 0)
        self.kline_layout.addWidget(nav_widget)
        self.kline_widget = KlineWidget()
        self.kline_layout.addWidget(self.kline_widget, 1)

        # 2. 信号列表页面
        self.signal_page = QWidget()
        self.signal_page.setObjectName("signalPage")
        signal_layout = QVBoxLayout(self.signal_page)
        signal_layout.setContentsMargins(5, 5, 5, 5)
        self.signal_table = SignalTableWidget()
        signal_layout.addWidget(self.signal_table)

        # ── 3. 设置页面 ──
        self.scan_widget = MarketScanWidget()
        self.scan_widget.scan_requested.connect(self._on_scan_requested)
        self.scan_widget.stop_requested.connect(self._on_scan_stop)
        self.scan_widget.open_stock_requested.connect(self._on_open_stock_from_scan)

        # ── 4. 设置页面 ──
        self.settings_widget = SettingsWidget()
        self.settings_widget.params_changed.connect(self._on_params_changed)

        # ── 添加到导航 ──
        self.addSubInterface(self.kline_page, FluentIcon.HOME, "行情分析")
        self.addSubInterface(self.signal_page, FluentIcon.DOCUMENT, "信号列表")
        self.addSubInterface(self.scan_widget, FluentIcon.SEARCH, "全市场扫描")
        self.addSubInterface(self.settings_widget, FluentIcon.SETTING, "设置",
                             NavigationItemPosition.BOTTOM)

    # ────────── 连接初始化 ──────────

    def _init_connect(self):
        """启动时后台连接服务器"""
        self.status_label.setText("正在连接通达信服务器...")
        QTimer.singleShot(10, self._do_connect)

    def _do_connect(self):
        """实际连接"""
        try:
            ok = self.fetcher.connect()
            self._connected = ok
            if ok:
                self.status_label.setStyleSheet("")
                self.status_label.setText("已连接 | 服务器: "
                                          f"{self.fetcher.ip}:{self.fetcher.port} | "
                                          "离线数据已启用")
                InfoBar.success("连接成功", f"通达信服务器 {self.fetcher.ip}",
                               parent=self)
            else:
                self.status_label.setText("连接失败 | 可使用已缓存离线数据")
                self.status_label.setStyleSheet(
                    f"color: {palette()['error']}; padding: 4px 8px;"
                )
        except Exception as e:
            self.status_label.setText(f"连接错误: {e}")

    # ────────── 事件处理 ──────────

    def _on_search(self):
        """查询股票"""
        code = self.search_box.text().strip()
        if not code:
            InfoBar.warning("提示", "请输入股票代码", parent=self)
            return

        period_text = self.period_combo.currentText()
        period_val = PERIOD_OPTIONS[self.period_combo.currentIndex()][1]

        self._start_work(code, period_val)

    def _on_refresh(self):
        """刷新当前股票数据"""
        code = self.search_box.text().strip()
        if not code:
            InfoBar.warning("提示", "请先查询股票", parent=self)
            return

        period_val = PERIOD_OPTIONS[self.period_combo.currentIndex()][1]
        self._start_work(code, period_val, force_download=True)

    def _on_params_changed(self, params: dict):
        """设置参数变更后重新计算"""
        ip = params.get("ip", TDX_IP)
        port = params.get("port", TDX_PORT)
        # 若 IP/端口改变，重建连接
        if ip != self.fetcher.ip or port != self.fetcher.port:
            self.fetcher.ip = ip
            self.fetcher.port = port
            self._do_connect()

        code = self.search_box.text().strip()
        if code:
            period_val = PERIOD_OPTIONS[self.period_combo.currentIndex()][1]
            self._start_work(code, period_val, params)

    def _start_work(self, code: str, category: int,
                    extra_params: dict = None,
                    force_download: bool = False):
        """在后台线程中执行数据获取 + 缠论计算"""
        # 防止重复点击
        if self._worker and self._worker.isRunning():
            InfoBar.info("提示", "正在计算中，请稍候...", parent=self)
            return

        # 状态提示
        action = "刷新" if force_download else "加载"
        self._state_tooltip = StateToolTip(
            "正在计算", f"{action} {code} 数据并进行缠论分解...", self
        )
        self._state_tooltip.show()

        params = self.settings_widget.get_params()
        if extra_params:
            params.update(extra_params)

        self._worker = WorkThread(self.fetcher, code, category, params,
                                  force_download=force_download)
        self._worker.progress_updated.connect(self._on_progress)
        self._worker.result_ready.connect(self._on_result)
        self._worker.work_finished.connect(self._on_work_finished)
        self._worker.start()

    # ────────── 线程回调 ──────────

    def _on_progress(self, text: str, percent: int):
        """更新进度"""
        if hasattr(self, '_state_tooltip') and self._state_tooltip:
            self._state_tooltip.setContent(text)
            self._state_tooltip.setTitle(f"{percent}%")

    def _on_result(self, df_raw, bi_list, zhongshu_list, signals, engine):
        """接收计算结果并更新界面"""
        # 更新 K 线图
        self.kline_widget.plot_data(
            df_raw, bi_list, zhongshu_list, signals,
        )

        # 更新信号表格
        self.signal_table.update_signals(signals)

        # 更新状态
        code = self.search_box.text().strip()
        self.status_label.setText(
            f"{code} | 笔: {len(bi_list)} | "
            f"中枢: {len(zhongshu_list)} | "
            f"信号: {len(signals)}"
        )

    def _on_work_finished(self, success: bool, error_msg: str):
        """工作线程结束"""
        if hasattr(self, '_state_tooltip') and self._state_tooltip:
            self._state_tooltip.setContent("完成" if success else error_msg)
            if success:
                self._state_tooltip.setState(True)  # 绿色
            else:
                self._state_tooltip.setState(False)  # 红色
            # 3 秒后自动关闭
            QTimer.singleShot(3000, self._state_tooltip.hide)

        if not success:
            InfoBar.error("错误", error_msg, parent=self)

    # ────────── 全市场扫描 ──────────

    def _on_scan_requested(self, options: dict):
        """启动全市场扫描。"""
        if self._scanner and self._scanner.isRunning():
            InfoBar.info("提示", "全市场扫描正在进行中", parent=self)
            return

        params = self.settings_widget.get_params()
        self._scanner = MarketScanThread(
            self.fetcher.ip,
            self.fetcher.port,
            options.get("category", 9),
            params=params,
            recent_bars=options.get("recent_bars", 5),
            bar_count=options.get("bar_count", 500),
            max_stocks=options.get("max_stocks", 0),
        )
        self._scanner.progress_updated.connect(self._on_scan_progress)
        self._scanner.result_found.connect(self.scan_widget.add_result)
        self._scanner.scan_finished.connect(self._on_scan_finished)
        self._scanner.start()

    def _on_scan_progress(self, text: str, percent: int,
                          scanned: int, total: int, found: int):
        self.scan_widget.set_progress(text, percent, scanned, total, found)

    def _on_scan_finished(self, success: bool, message: str, results):
        self.scan_widget.finish_scan(success, message)
        if success:
            InfoBar.success("扫描完成", message, parent=self)
        else:
            InfoBar.error("扫描失败", message, parent=self)

    def _on_scan_stop(self):
        if self._scanner and self._scanner.isRunning():
            self._scanner.stop()
            self.scan_widget.scan_status_label.setText("正在停止扫描...")

    def _on_open_stock_from_scan(self, code: str):
        self.search_box.setText(code)
        try:
            self.switchTo(self.kline_page)
        except Exception:
            pass
        period_val = PERIOD_OPTIONS[self.period_combo.currentIndex()][1]
        self._start_work(code, period_val)

    # ────────── 窗口关闭 ──────────

    def closeEvent(self, event):
        """窗口关闭时清理资源"""
        if self._worker and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(1000)
        if self._scanner and self._scanner.isRunning():
            self._scanner.stop()
            self._scanner.wait(2000)
        self.fetcher.disconnect()
        event.accept()
