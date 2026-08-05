"""
信号表格组件 — 以 QTableWidget 显示买卖点信号
"""
import pandas as pd
from typing import List, Dict

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QBrush
from PyQt5.QtWidgets import (
    QHeaderView, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QLabel,
)
from qfluentwidgets import TableWidget, PrimaryPushButton
from ui.theme import palette, table_item_background


_SIGNAL_COLORS = {
    "buy1": QColor("#dc2626"),
    "buy2": QColor("#ea580c"),
    "buy3": QColor("#d97706"),
    "sell1": QColor("#16a34a"),
    "sell2": QColor("#059669"),
    "sell3": QColor("#15803d"),
}

_LEVEL_NAMES = {1: "一", 2: "二", 3: "三"}
_TYPE_NAMES = {"buy": "买", "sell": "卖"}


class SignalTableWidget(QWidget):
    """以表格形式展示买卖点信号"""

    signal_selected = pyqtSignal(dict)  # 选中某一行时发送信号详情

    def __init__(self, parent=None):
        super().__init__(parent)

        # ── 标题 ──
        self.title_label = QLabel("买卖点信号列表")

        # ── 表格 ──
        self.table = TableWidget(self)
        self.table.setBorderVisible(True)
        self.table.setBorderRadius(4)
        self.table.setWordWrap(False)

        # 列定义
        self._columns = ["序号", "时间", "价格", "类型", "级别", "描述", "可信度"]
        self.table.setColumnCount(len(self._columns))
        self.table.setHorizontalHeaderLabels(self._columns)

        # 表头样式
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)

        # 选中事件
        self.table.itemClicked.connect(self._on_item_clicked)

        # ── 无数据标签 ──
        self.empty_label = QLabel("暂无信号，请先加载股票数据")
        self.empty_label.setAlignment(Qt.AlignCenter)

        # ── 布局 ──
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.title_label)
        layout.addWidget(self.table)
        layout.addWidget(self.empty_label)

        self.empty_label.show()
        self.table.hide()
        self.apply_theme()

    def apply_theme(self):
        """Apply current system/light/dark theme colors."""
        p = palette()
        self.title_label.setStyleSheet(
            f"font-size: 17px; font-weight: 700; color: {p['title']}; "
            "padding: 10px 8px;"
        )
        self.empty_label.setStyleSheet(
            f"color: {p['empty']}; font-size: 14px; padding: 20px;"
        )
        for row in range(self.table.rowCount()):
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item:
                    item.setBackground(QBrush(QColor(table_item_background(row))))

    # ────────── 数据更新 ──────────

    def update_signals(self, signals: List[Dict]):
        """更新表格数据"""
        self.table.setRowCount(0)
        self.table.clearContents()

        if not signals:
            self.empty_label.show()
            self.table.hide()
            return

        self.empty_label.hide()
        self.table.show()
        self.table.setRowCount(len(signals))

        for row, sig in enumerate(signals):
            # 序号
            self._set_item(row, 0, str(row + 1), center=True)
            # 时间
            self._set_item(row, 1, str(sig.get("date", "")), center=True)
            # 价格
            self._set_item(row, 2, f"{sig.get('price', 0):.2f}", center=True)
            # 类型
            sig_type = sig.get("signal_type", "buy")
            level = sig.get("level", 1)
            type_name = _TYPE_NAMES.get(sig_type, "?")
            self._set_item(row, 3, type_name, center=True,
                           color=_SIGNAL_COLORS.get(f"{sig_type}{level}"))
            # 级别
            level_name = _LEVEL_NAMES.get(level, f"{level}")
            self._set_item(row, 4, level_name, center=True)
            # 描述
            self._set_item(row, 5, sig.get("description", ""))
            # 可信度
            conf = sig.get("confidence", 0)
            conf_str = f"{conf * 100:.0f}%"
            it = self._set_item(row, 6, conf_str, center=True)
            self._color_by_confidence(it, conf)

    def _set_item(self, row: int, col: int, text: str,
                  center: bool = False,
                  color: QColor = None) -> QTableWidgetItem:
        """设置单元格"""
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if center:
            item.setTextAlignment(Qt.AlignCenter)
        if color:
            item.setForeground(QBrush(color))
        item.setBackground(QBrush(QColor(table_item_background(row))))
        self.table.setItem(row, col, item)
        return item

    def _color_by_confidence(self, item: QTableWidgetItem, conf: float):
        """根据可信度着色"""
        if conf >= 0.8:
            item.setForeground(QBrush(QColor("#16a34a")))
        elif conf >= 0.6:
            item.setForeground(QBrush(QColor("#ca8a04")))
        else:
            item.setForeground(QBrush(QColor("#ea580c")))

    def _on_item_clicked(self, item):
        """行点击事件"""
        row = item.row()
        # 收集整行数据
        data = {}
        for col in range(self.table.columnCount()):
            header = self._columns[col]
            it = self.table.item(row, col)
            data[header] = it.text() if it else ""
        self.signal_selected.emit(data)
