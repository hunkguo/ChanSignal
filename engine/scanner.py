"""
全市场扫描辅助函数。

该模块只负责把单股缠论计算结果整理为扫描表格需要的数据结构，
不直接访问网络，便于 UI 线程和后续测试复用。
"""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd

from config import PERIOD_MAP


LEVEL_NAMES = {1: "一", 2: "二", 3: "三"}
TYPE_NAMES = {"buy": "买", "sell": "卖"}


def _date_key(value) -> str:
    """将 pandas/pytdx 日期值统一成 YYYY-MM-DD 字符串。"""
    if value is None or value == "":
        return ""
    try:
        return pd.Timestamp(value).date().isoformat()
    except Exception:
        text = str(value)
        return text[:10] if len(text) >= 10 else text


def format_signal_name(signal: Dict) -> str:
    """返回一买、二卖等短标签。"""
    level = int(signal.get("level", 0) or 0)
    sig_type = signal.get("signal_type", "")
    return f"{LEVEL_NAMES.get(level, str(level))}{TYPE_NAMES.get(sig_type, '')}"


def extract_recent_signals(signals: List[Dict],
                           df_raw: pd.DataFrame,
                           recent_bars: int = 5) -> List[Dict]:
    """筛选最近 N 根 K 线内出现的信号。

    recent_bars <= 0 表示不限制时间窗口。
    """
    if not signals or df_raw is None or df_raw.empty or "date" not in df_raw.columns:
        return []

    date_index = {}
    for idx, date_value in enumerate(df_raw["date"]):
        date_index[_date_key(date_value)] = idx
        date_index[str(date_value)] = idx

    min_index = 0
    if recent_bars and recent_bars > 0:
        min_index = max(0, len(df_raw) - recent_bars)

    recent = []
    for signal in signals:
        key = _date_key(signal.get("date"))
        bar_index = date_index.get(key)
        if bar_index is None:
            bar_index = date_index.get(str(signal.get("date")))
        if bar_index is None:
            continue
        if bar_index < min_index:
            continue

        row = dict(signal)
        row["_bar_index"] = bar_index
        row["date"] = key
        recent.append(row)

    recent.sort(key=lambda item: (item.get("_bar_index", -1),
                                  item.get("confidence", 0)), reverse=True)
    return recent


def build_scan_result(stock: Dict,
                      signal: Dict,
                      df_raw: pd.DataFrame,
                      category: int) -> Dict:
    """把单个信号整理为扫描结果行。"""
    latest = df_raw.iloc[-1]
    latest_close = float(latest.get("close", 0) or 0)
    prev_close = latest_close
    if len(df_raw) >= 2:
        prev_close = float(df_raw.iloc[-2].get("close", latest_close) or latest_close)

    change_pct = 0.0
    if prev_close:
        change_pct = (latest_close - prev_close) / prev_close * 100

    signal_type = signal.get("signal_type", "")
    level = int(signal.get("level", 0) or 0)
    confidence = float(signal.get("confidence", 0) or 0)

    return {
        "code": str(stock.get("code", "")).zfill(6),
        "name": stock.get("name", ""),
        "market": stock.get("market", ""),
        "exchange": stock.get("exchange", ""),
        "period": PERIOD_MAP.get(category, str(category)),
        "signal": format_signal_name(signal),
        "signal_type": signal_type,
        "level": level,
        "date": signal.get("date", ""),
        "price": float(signal.get("price", 0) or 0),
        "latest_close": latest_close,
        "change_pct": change_pct,
        "confidence": confidence,
        "description": signal.get("description", ""),
        "bar_index": signal.get("_bar_index"),
    }
