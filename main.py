#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
缠讯 ChanSignal — 股票交易缠论买卖点识别系统

运行入口
══════════════════════════════════════════
使用方法:
    python main.py

依赖:
    pip install pytdx pandas numpy pyqt5 pyqtgraph PyQt-Fluent-Widgets

系统要求: Python ≥ 3.8
══════════════════════════════════════════
"""
import sys
import os as _os

# 确保项目根目录在 sys.path 中（适配 pyinstaller 打包）
_root_dir = _os.path.dirname(_os.path.abspath(__file__))
if _root_dir not in sys.path:
    sys.path.insert(0, _root_dir)

# ── 高 DPI 支持 ──
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

# ── 主题设置 ──
from qfluentwidgets import setTheme, Theme

setTheme(Theme.AUTO)

# ── 主窗口 ──
from ui.main_window import MainWindow


def main():
    """程序入口"""
    app = QApplication(sys.argv)
    app.setApplicationName("缠讯 ChanSignal")
    app.setOrganizationName("ChanSignal")
    asset_root = getattr(sys, "_MEIPASS", _root_dir)
    icon_path = _os.path.join(asset_root, "resources", "icons", "chansignal.ico")
    if _os.path.isfile(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
