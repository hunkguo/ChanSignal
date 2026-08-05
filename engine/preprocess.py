"""
包含处理模块 — 对原始 K 线进行相邻包含关系合并
"""
import pandas as pd
import numpy as np
from typing import List, Tuple


def _is_contain(high1: float, low1: float, high2: float, low2: float) -> bool:
    """判断两根 K 线是否具有包含关系"""
    return (high1 >= high2 and low1 <= low2) or (high2 >= high1 and low2 <= low1)


def process_inclusion(klines: pd.DataFrame) -> pd.DataFrame:
    """K 线包含处理（标准缠论算法）

    遍历 K 线序列，当发现相邻两根存在包含关系时，
    根据前一根的趋势方向进行合并：
      - 上升趋势（前一根为上升）：取高高 — max(high), max(low)
      - 下降趋势（前一根为下降）：取低低 — min(high), min(low)

    参数
    ----------
    klines : DataFrame
        需要包含 date, open, close, high, low 列

    返回
    -------
    DataFrame
        处理后的 K 线，结构与输入一致
    """
    if klines is None or len(klines) < 3:
        return klines.copy() if klines is not None else pd.DataFrame()

    df = klines.copy().reset_index(drop=True)
    df["_raw_index"] = df.index
    df["raw_start_index"] = df["_raw_index"]
    df["raw_end_index"] = df["_raw_index"]
    df["high_raw_index"] = df["_raw_index"]
    df["low_raw_index"] = df["_raw_index"]
    df["high_date"] = df["date"]
    df["low_date"] = df["date"]
    # 添加趋势方向标记
    # 用收盘价判断: 阳线(close>=open)为上升，阴线为下降
    df["_up"] = df["close"] >= df["open"]

    result = []
    i = 0
    n = len(df)

    while i < n:
        if i == 0:
            result.append(df.iloc[i].to_dict())
            i += 1
            continue

        current = df.iloc[i]
        prev_s_idx = len(result) - 1
        prev = result[prev_s_idx]

        if _is_contain(prev["high"], prev["low"],
                       current["high"], current["low"]):
            # 有包含关系 → 合并
            # 判断前一根的趋势方向（用前一根自身的涨跌判断）
            prev_up = prev["_up"]

            if prev_up:
                # 上升趋势：取高高
                if prev["high"] >= current["high"]:
                    new_high = prev["high"]
                    high_raw_index = prev["high_raw_index"]
                    high_date = prev["high_date"]
                else:
                    new_high = current["high"]
                    high_raw_index = current["high_raw_index"]
                    high_date = current["high_date"]

                if prev["low"] >= current["low"]:
                    new_low = prev["low"]
                    low_raw_index = prev["low_raw_index"]
                    low_date = prev["low_date"]
                else:
                    new_low = current["low"]
                    low_raw_index = current["low_raw_index"]
                    low_date = current["low_date"]
            else:
                # 下降趋势：取低低
                if prev["high"] <= current["high"]:
                    new_high = prev["high"]
                    high_raw_index = prev["high_raw_index"]
                    high_date = prev["high_date"]
                else:
                    new_high = current["high"]
                    high_raw_index = current["high_raw_index"]
                    high_date = current["high_date"]

                if prev["low"] <= current["low"]:
                    new_low = prev["low"]
                    low_raw_index = prev["low_raw_index"]
                    low_date = prev["low_date"]
                else:
                    new_low = current["low"]
                    low_raw_index = current["low_raw_index"]
                    low_date = current["low_date"]

            # 更新前一根
            result[prev_s_idx]["high"] = new_high
            result[prev_s_idx]["low"] = new_low
            result[prev_s_idx]["raw_end_index"] = current["raw_end_index"]
            result[prev_s_idx]["date"] = current["date"]
            result[prev_s_idx]["high_raw_index"] = high_raw_index
            result[prev_s_idx]["low_raw_index"] = low_raw_index
            result[prev_s_idx]["high_date"] = high_date
            result[prev_s_idx]["low_date"] = low_date
            # 保留成交量合计
            result[prev_s_idx]["vol"] = prev.get("vol", 0) + current.get("vol", 0)
            # 用原前一根的收盘价（保留 K 线实体方向），但为后续计算修正方向
            # 实际上合并后 K 线的 open/close 不影响分型判断，但保留原值
            result[prev_s_idx]["_up"] = result[prev_s_idx]["close"] >= result[prev_s_idx]["open"]
        else:
            # 无包含关系，直接追加
            result.append(current.to_dict())

        i += 1

    out = pd.DataFrame(result)
    # 删除辅助列
    drop_cols = [c for c in ("_up", "_raw_index") if c in out.columns]
    if drop_cols:
        out.drop(columns=drop_cols, inplace=True)
    return out
