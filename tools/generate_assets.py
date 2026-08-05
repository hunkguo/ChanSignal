"""Generate local raster assets for ChanSignal.

Uses PyQt only, so it works without Pillow or external image services.
"""
from __future__ import annotations

import os
import struct
import sys

from PyQt5.QtCore import QByteArray, QBuffer, QIODevice, QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PyQt5.QtWidgets import QApplication


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_DIR = os.path.join(ROOT, "resources", "icons")
MARKETING_DIR = os.path.join(ROOT, "marketing")


def ensure_dirs():
    os.makedirs(ICON_DIR, exist_ok=True)
    os.makedirs(MARKETING_DIR, exist_ok=True)


def png_bytes(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def write_ico(path: str, images: list[QImage]):
    payloads = [png_bytes(img) for img in images]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    for image, payload in zip(images, payloads):
        width = image.width()
        height = image.height()
        entries.append(struct.pack(
            "<BBBBHHII",
            0 if width >= 256 else width,
            0 if height >= 256 else height,
            0,
            0,
            1,
            32,
            len(payload),
            offset,
        ))
        offset += len(payload)
    with open(path, "wb") as f:
        f.write(header)
        for entry in entries:
            f.write(entry)
        for payload in payloads:
            f.write(payload)


def rounded_rect(p: QPainter, rect: QRectF, radius: float, color: QColor,
                 pen: QPen | None = None):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    p.fillPath(path, color)
    if pen:
        p.setPen(pen)
        p.drawPath(path)


def set_font(p: QPainter, size: int, weight: int = QFont.Normal):
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(size)
    font.setWeight(weight)
    p.setFont(font)


def draw_label(p: QPainter, x: int, y: int, text: str,
               size: int, color: str = "#ffffff",
               weight: int = QFont.Normal):
    set_font(p, size, weight)
    p.setPen(QColor(color))
    p.drawText(QPointF(x, y), text)


def draw_chart(p: QPainter, rect: QRectF, accent: str = "#2f80ed"):
    rounded_rect(p, rect, 18, QColor("#151a24"), QPen(QColor("#2c3546"), 1))
    p.save()
    p.setClipRect(rect.adjusted(18, 18, -18, -18))
    grid_pen = QPen(QColor("#263143"), 1)
    p.setPen(grid_pen)
    for i in range(1, 6):
        x = rect.left() + rect.width() * i / 6
        p.drawLine(int(x), int(rect.top() + 18), int(x), int(rect.bottom() - 18))
    for i in range(1, 5):
        y = rect.top() + rect.height() * i / 5
        p.drawLine(int(rect.left() + 18), int(y), int(rect.right() - 18), int(y))

    candles = [
        (36, 170, 118, 205, True), (72, 138, 92, 181, True),
        (108, 118, 151, 188, False), (144, 150, 107, 171, True),
        (180, 105, 72, 145, True), (216, 79, 132, 157, False),
        (252, 128, 88, 150, True), (288, 86, 57, 118, True),
        (324, 62, 97, 130, False), (360, 94, 51, 112, True),
    ]
    scale_x = rect.width() / 430
    base_x = rect.left() + 24
    base_y = rect.top() + rect.height() - 36
    for x, o, c, h, up in candles:
        px = base_x + x * scale_x
        high_y = rect.top() + 24 + h * 0.72
        open_y = rect.top() + 24 + o * 0.72
        close_y = rect.top() + 24 + c * 0.72
        color = QColor("#ff4d57" if up else "#22c55e")
        p.setPen(QPen(color, 3))
        p.drawLine(int(px), int(high_y), int(px), int(base_y - 16))
        body = QRectF(px - 8, min(open_y, close_y), 16,
                      max(12, abs(open_y - close_y)))
        rounded_rect(p, body, 3, color)

    line_points = [
        QPointF(rect.left() + 42, rect.bottom() - 70),
        QPointF(rect.left() + 120, rect.bottom() - 132),
        QPointF(rect.left() + 200, rect.bottom() - 94),
        QPointF(rect.left() + 292, rect.bottom() - 168),
        QPointF(rect.left() + 382, rect.bottom() - 112),
    ]
    p.setPen(QPen(QColor(accent), 4))
    for a, b in zip(line_points, line_points[1:]):
        p.drawLine(a, b)
    p.setBrush(QColor("#fbbf24"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(line_points[3], 9, 9)
    p.restore()


def icon_image(size: int) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#101827"))
    g.setColorAt(0.55, QColor("#12303a"))
    g.setColorAt(1, QColor("#1f6f68"))
    path = QPainterPath()
    pad = size * 0.08
    path.addRoundedRect(QRectF(pad, pad, size - 2 * pad, size - 2 * pad),
                        size * 0.18, size * 0.18)
    p.fillPath(path, g)
    border_color = QColor("#ffffff")
    border_color.setAlpha(55)
    p.setPen(QPen(border_color, max(2, int(size * 0.012))))
    p.drawPath(path)

    chart = QRectF(size * 0.20, size * 0.27, size * 0.60, size * 0.45)
    p.setPen(QPen(QColor("#2dd4bf"), max(5, int(size * 0.035))))
    pts = [
        QPointF(chart.left(), chart.bottom()),
        QPointF(chart.left() + chart.width() * 0.22, chart.top() + chart.height() * 0.50),
        QPointF(chart.left() + chart.width() * 0.44, chart.top() + chart.height() * 0.68),
        QPointF(chart.left() + chart.width() * 0.72, chart.top() + chart.height() * 0.22),
        QPointF(chart.right(), chart.top() + chart.height() * 0.38),
    ]
    for a, b in zip(pts, pts[1:]):
        p.drawLine(a, b)
    p.setBrush(QColor("#f59e0b"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(pts[3], size * 0.045, size * 0.045)

    set_font(p, int(size * 0.19), QFont.Black)
    p.setPen(QColor("#f8fafc"))
    p.drawText(QRectF(0, size * 0.68, size, size * 0.18), Qt.AlignCenter, "CS")
    p.end()
    return img


def poster_base(width: int = 1200, height: int = 900) -> tuple[QImage, QPainter]:
    img = QImage(width, height, QImage.Format_ARGB32)
    g = QLinearGradient(0, 0, width, height)
    g.setColorAt(0, QColor("#111318"))
    g.setColorAt(0.52, QColor("#19212b"))
    g.setColorAt(1, QColor("#142d2c"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.fillRect(0, 0, width, height, g)
    return img, p


def save_cover():
    img, p = poster_base()
    draw_label(p, 72, 118, "缠讯 ChanSignal", 64, "#f8fafc", QFont.Black)
    draw_label(p, 76, 174, "股票交易缠论买卖点识别系统", 30, "#cbd5e1", QFont.DemiBold)
    draw_label(p, 76, 226, "全市场扫描 · K线结构分解 · 一二三买卖点标注 · 离线数据复用", 24, "#8fd8c8")
    for i, (title, desc, color) in enumerate([
        ("全市场扫描", "自动遍历A股股票，筛出近期信号", "#2f80ed"),
        ("缠论结构", "分型、笔、中枢、买卖点同屏呈现", "#f59e0b"),
        ("离线数据", "缓存与程序同目录，换电脑也能复用", "#22c55e"),
    ]):
        x = 76 + i * 338
        rounded_rect(p, QRectF(x, 660, 298, 118), 16,
                     QColor("#18212d"), QPen(QColor(color), 2))
        draw_label(p, x + 24, 708, title, 28, "#ffffff", QFont.Bold)
        draw_label(p, x + 24, 748, desc, 18, "#aab4c2")
    draw_chart(p, QRectF(690, 258, 420, 320), "#2dd4bf")
    draw_label(p, 76, 838, "适合复盘、选股、盯盘前信号筛查", 26, "#e5e7eb", QFont.DemiBold)
    p.end()
    img.save(os.path.join(MARKETING_DIR, "xianyu-cover.png"))


def save_scan_image():
    img, p = poster_base()
    draw_label(p, 72, 110, "全市场扫描结果一屏掌握", 48, "#f8fafc", QFont.Black)
    draw_label(p, 76, 158, "按近期K线窗口筛选，减少历史信号干扰", 24, "#a7b3c4")
    table = QRectF(70, 220, 1060, 540)
    rounded_rect(p, table, 18, QColor("#151a24"), QPen(QColor("#2c3546"), 1))
    headers = ["代码", "名称", "周期", "信号", "时间", "最新价", "可信度"]
    xs = [105, 245, 395, 535, 680, 840, 1000]
    for x, h in zip(xs, headers):
        draw_label(p, x, 270, h, 20, "#dbe4f0", QFont.Bold)
    rows = [
        ("600519", "贵州茅台", "日线", "二买", "2026-06-26", "1512.30", "80%"),
        ("300750", "宁德时代", "日线", "三买", "2026-06-25", "215.64", "75%"),
        ("000001", "平安银行", "60分钟", "一卖", "2026-06-26", "12.18", "80%"),
        ("688981", "中芯国际", "日线", "一买", "2026-06-24", "86.42", "70%"),
    ]
    y = 332
    for idx, row in enumerate(rows):
        bg = QColor("#1d2430" if idx % 2 == 0 else "#202938")
        rounded_rect(p, QRectF(94, y - 36, 985, 54), 10, bg)
        for x, text in zip(xs, row):
            color = "#ff5a5f" if text.endswith("买") else "#22c55e" if text.endswith("卖") else "#e5e7eb"
            draw_label(p, x, y, text, 20, color, QFont.DemiBold if text.endswith(("买", "卖")) else QFont.Normal)
        y += 86
    draw_label(p, 82, 830, "双击结果即可打开单股K线图，继续看笔、中枢和买卖点标注。", 24, "#cbd5e1")
    p.end()
    img.save(os.path.join(MARKETING_DIR, "xianyu-scan.png"))


def save_offline_image():
    img, p = poster_base()
    draw_label(p, 72, 120, "数据和程序放在一起", 52, "#f8fafc", QFont.Black)
    draw_label(p, 76, 172, "发送给别人时，可单独附带 offline_data 离线目录，减少重复下载。", 24, "#b6c2d2")
    rounded_rect(p, QRectF(118, 265, 420, 360), 22, QColor("#171f2a"), QPen(QColor("#334155"), 2))
    draw_label(p, 166, 345, "ChanSignal.exe", 34, "#ffffff", QFont.Bold)
    draw_label(p, 166, 405, "resources/icons", 24, "#93c5fd")
    draw_label(p, 166, 462, "offline_data/kline", 24, "#86efac")
    draw_label(p, 166, 520, "stock_list.csv", 24, "#fbbf24")
    p.setPen(QPen(QColor("#2dd4bf"), 6))
    p.drawLine(590, 445, 770, 445)
    p.drawLine(740, 410, 780, 445)
    p.drawLine(740, 480, 780, 445)
    rounded_rect(p, QRectF(800, 295, 300, 300), 28, QColor("#112c2b"), QPen(QColor("#2dd4bf"), 2))
    draw_label(p, 854, 405, "离线复用", 42, "#f8fafc", QFont.Black)
    draw_label(p, 852, 462, "少等待", 34, "#8fd8c8", QFont.Bold)
    draw_label(p, 852, 512, "少流量", 34, "#8fd8c8", QFont.Bold)
    draw_label(p, 90, 815, "适合交付、演示、复盘环境迁移。", 26, "#e5e7eb", QFont.DemiBold)
    p.end()
    img.save(os.path.join(MARKETING_DIR, "xianyu-offline-data.png"))


def save_analysis_image():
    img, p = poster_base()
    draw_label(p, 72, 108, "K线结构和信号同屏展示", 48, "#f8fafc", QFont.Black)
    draw_label(p, 76, 156, "笔、中枢、一买二买三买、一卖二卖三卖，复盘更直观。", 24, "#a7b3c4")
    draw_chart(p, QRectF(120, 220, 960, 500), "#2f80ed")
    rounded_rect(p, QRectF(220, 610, 128, 48), 12, QColor("#371b22"), QPen(QColor("#ff5a5f"), 2))
    draw_label(p, 248, 642, "二买", 24, "#ff7b82", QFont.Bold)
    rounded_rect(p, QRectF(790, 296, 128, 48), 12, QColor("#143225"), QPen(QColor("#22c55e"), 2))
    draw_label(p, 818, 328, "一卖", 24, "#4ade80", QFont.Bold)
    draw_label(p, 78, 832, "为交易决策提供结构化参考，不替代个人判断。", 24, "#cbd5e1")
    p.end()
    img.save(os.path.join(MARKETING_DIR, "xianyu-analysis.png"))


def main():
    app = QApplication(sys.argv)
    ensure_dirs()
    base = icon_image(1024)
    base.save(os.path.join(ICON_DIR, "chansignal.png"))
    sizes = [256, 128, 64, 48, 32, 16]
    images = [
        base.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        for size in sizes
    ]
    write_ico(os.path.join(ICON_DIR, "chansignal.ico"), images)
    save_cover()
    save_scan_image()
    save_offline_image()
    save_analysis_image()
    app.quit()


if __name__ == "__main__":
    main()
