"""
买卖点信号判定模块
根据笔、中枢、背驰信息判断一买/二买/三买/一卖/二卖/三卖
"""
import pandas as pd
import numpy as np
from typing import List, Dict, Optional, Tuple
from engine.bi import divide_bi
from engine.zhongshu import identify_zhongshu, check_in_zhongshu
from config import ZHONGSHU_TOLERANCE


# ── 辅助: 计算 MACD ──
def calc_macd(df: pd.DataFrame,
              fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """计算 MACD 指标

    返回 df 增加 macd, signal, histogram 列
    """
    df = df.copy()
    close = df["close"].values.astype(float)

    # EMA 计算
    def ema(arr, period):
        result = np.zeros_like(arr)
        multiplier = 2.0 / (period + 1)
        result[0] = arr[0]
        for i in range(1, len(arr)):
            result[i] = (arr[i] - result[i - 1]) * multiplier + result[i - 1]
        return result

    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line

    df["macd"] = macd_line
    df["macd_signal"] = signal_line
    df["macd_hist"] = histogram
    return df


def _calc_ma(df: pd.DataFrame, period: int = 5) -> pd.Series:
    """计算移动平均线"""
    return df["close"].rolling(window=period, min_periods=1).mean()


# ── 主函数 ──

def find_signals(df_raw: pd.DataFrame,
                 df_processed: pd.DataFrame,
                 bi_list: List[Dict],
                 zhongshu_list: List[Dict],
                 min_bi_length: int = 4,
                 tolerance: float = ZHONGSHU_TOLERANCE) -> List[Dict]:
    """根据缠论分解结果，识别买卖点

    参数
    ----------
    df_raw : DataFrame
        原始 K 线数据（含 date, open, close, high, low 等）
    df_processed : DataFrame
        包含处理后的 K 线数据（含 fractal, fractal_value）
    bi_list : List[Dict]
        笔列表
    zhongshu_list : List[Dict]
        中枢列表
    min_bi_length : int
    tolerance : float

    返回
    -------
    List[Dict]
        每个元素: {date, price, signal_type: str, level: int,
                   description: str, confidence: float}
        其中 signal_type: "buy" / "sell"
    """
    signals = []

    if not bi_list or len(bi_list) < 2:
        return signals

    # 计算 MACD
    df_macd = calc_macd(df_raw)
    # map MACD 到分型索引
    macd_hist = df_macd["macd_hist"].values

    # ── 一买判定 ──
    # 条件：下跌趋势最后一个笔的底分型 + 背驰（MACD 面积缩小）
    buy1 = _find_first_buy(bi_list, df_processed, macd_hist, zhongshu_list)
    if buy1:
        signals.append(buy1)

    # ── 二买判定 ──
    # 条件：一买之后的回调笔，其底分型不低于一买低点
    buy2 = _find_second_buy(bi_list, df_processed, buy1)
    if buy2:
        signals.append(buy2)

    # ── 三买判定 ──
    # 条件：向上突破中枢后，回调不进入中枢
    buy3 = _find_third_buy(bi_list, df_processed, zhongshu_list, "buy")
    if buy3:
        signals.append(buy3)

    # ── 一卖判定 ──
    sell1 = _find_first_sell(bi_list, df_processed, macd_hist, zhongshu_list)
    if sell1:
        signals.append(sell1)

    # ── 二卖判定 ──
    sell2 = _find_second_sell(bi_list, df_processed, sell1)
    if sell2:
        signals.append(sell2)

    # ── 三卖判定 ──
    sell3 = _find_third_buy(bi_list, df_processed, zhongshu_list, "sell")
    if sell3:
        signals.append(sell3)

    return signals


# ────────── 一买 ──────────

def _find_first_buy(bi_list, df_processed, macd_hist, zhongshu_list):
    """一买：下跌趋势最后一个笔的底分型 + 底背驰"""
    if len(bi_list) < 2:
        return None

    # 找最后一段下跌笔
    last_bi = bi_list[-1]
    if last_bi["bi_type"] != "down":
        return None

    # 取该笔的底分型价格
    end_idx = last_bi["end_index"]
    end_price = last_bi["end_price"]

    # 检查是否有中枢在附近
    has_zs_nearby = False
    for zs in zhongshu_list:
        if zs["end_bi_index"] >= len(bi_list) - 3:
            has_zs_nearby = True
            break
    if not has_zs_nearby:
        return None

    # 背驰判断：比较两段下跌笔的 MACD 面积
    beichi = _check_divergence(bi_list, macd_hist, "bottom")

    confidence = 0.5
    if beichi:
        confidence = 0.8

    return {
        "date": last_bi["end_date"],
        "price": end_price,
        "signal_type": "buy",
        "level": 1,
        "description": "一买：下跌背驰底分型",
        "confidence": confidence,
    }


# ────────── 一卖 ──────────

def _find_first_sell(bi_list, df_processed, macd_hist, zhongshu_list):
    """一卖：上涨趋势最后一个笔的顶分型 + 顶背驰"""
    if len(bi_list) < 2:
        return None

    last_bi = bi_list[-1]
    if last_bi["bi_type"] != "up":
        return None

    end_idx = last_bi["end_index"]
    end_price = last_bi["end_price"]

    has_zs_nearby = False
    for zs in zhongshu_list:
        if zs["end_bi_index"] >= len(bi_list) - 3:
            has_zs_nearby = True
            break

    beichi = _check_divergence(bi_list, macd_hist, "top")

    confidence = 0.5
    if beichi and has_zs_nearby:
        confidence = 0.8

    return {
        "date": last_bi["end_date"],
        "price": end_price,
        "signal_type": "sell",
        "level": 1,
        "description": "一卖：上涨背驰顶分型",
        "confidence": confidence,
    }


# ────────── 二买 ──────────

def _find_second_buy(bi_list, df_processed, buy1_signal):
    """二买：一买后第一次回调不破前低"""
    if buy1_signal is None:
        return None

    buy1_price = buy1_signal["price"]

    # 在一买之后的笔中找回调底分型
    for bi in bi_list:
        if bi["bi_type"] == "down":
            end_idx = bi["end_index"]
            end_price = bi["end_price"]
            if end_price >= buy1_price * 0.995:  # 允许 0.5% 误差
                return {
                    "date": bi["end_date"],
                    "price": end_price,
                    "signal_type": "buy",
                    "level": 2,
                    "description": "二买：回调不破一买低点",
                    "confidence": 0.7,
                }
    return None


# ────────── 二卖 ──────────

def _find_second_sell(bi_list, df_processed, sell1_signal):
    """二卖：一卖后第一次反弹不过前高"""
    if sell1_signal is None:
        return None

    sell1_price = sell1_signal["price"]

    for bi in bi_list:
        if bi["bi_type"] == "up":
            end_idx = bi["end_index"]
            end_price = bi["end_price"]
            if end_price <= sell1_price * 1.005:  # 允许 0.5% 误差
                return {
                    "date": bi["end_date"],
                    "price": end_price,
                    "signal_type": "sell",
                    "level": 2,
                    "description": "二卖：反弹不过一卖高点",
                    "confidence": 0.7,
                }
    return None


# ────────── 三买 / 三卖 ──────────

def _find_third_buy(bi_list, df_processed, zhongshu_list, mode="buy"):
    """三买 / 三卖

    三买：向上突破中枢后，回调不进入中枢
    三卖：跌破中枢后，反弹不进入中枢
    """
    if not zhongshu_list or len(bi_list) < 3:
        return None

    # 取最后一个中枢
    zs = zhongshu_list[-1]

    if mode == "buy":
        # 检查是否有笔向上突破中枢上沿
        for bi in reversed(bi_list):
            if bi["bi_type"] == "up" and bi["end_price"] > zs["zs_high"]:
                # 再找之后的回调笔（向下笔），且不进入中枢
                idx = bi_list.index(bi)
                for jb in bi_list[idx + 1:]:
                    if jb["bi_type"] == "down":
                        if jb["low"] > zs["zs_high"]:
                            return {
                                "date": jb["end_date"],
                                "price": jb["end_price"],
                                "signal_type": "buy",
                                "level": 3,
                                "description": "三买：突破中枢后回踩不进入",
                                "confidence": 0.75,
                            }
                        # 进入了中枢，不是三买
                        break
                break
        return None
    else:
        # 三卖
        for bi in reversed(bi_list):
            if bi["bi_type"] == "down" and bi["end_price"] < zs["zs_low"]:
                idx = bi_list.index(bi)
                for jb in bi_list[idx + 1:]:
                    if jb["bi_type"] == "up":
                        if jb["high"] < zs["zs_low"]:
                            return {
                                "date": jb["end_date"],
                                "price": jb["end_price"],
                                "signal_type": "sell",
                                "level": 3,
                                "description": "三卖：跌破中枢后反弹不进入",
                                "confidence": 0.75,
                            }
                        break
                break
        return None


# ────────── 背驰检测 ──────────

def _check_divergence(bi_list: List[Dict],
                      macd_hist: np.ndarray,
                      direction: str = "bottom") -> bool:
    """检查最后两段同向笔的 MACD 面积是否背驰

    参数
    ----------
    bi_list : 笔列表
    macd_hist : MACD 柱形图值
    direction : "bottom" 为底背驰（看下跌笔），"top" 为顶背驰（看上漲笔）

    返回
    -------
    bool 是否背驰
    """
    if len(bi_list) < 4:
        return False

    # 取最后两段同向笔
    same_bis = []
    for bi in reversed(bi_list):
        if (direction == "bottom" and bi["bi_type"] == "down") \
           or (direction == "top" and bi["bi_type"] == "up"):
            same_bis.append(bi)
            if len(same_bis) == 2:
                break

    if len(same_bis) < 2:
        return False

    # 计算每段笔范围内的 MACD 面积（MACD 柱绝对值之和）
    areas = []
    for bi in same_bis:
        s = int(bi.get("raw_start_index", bi["start_index"]))
        e = int(bi.get("raw_end_index", bi["end_index"]))
        if e < s:
            s, e = e, s
        if s >= len(macd_hist) or e >= len(macd_hist):
            return False
        area = np.sum(np.abs(macd_hist[s:e + 1]))
        areas.append(area)

    # 如果最后一段面积 < 前一段面积，且价格更极端，则为背驰
    if direction == "bottom":
        # 底背驰：价格更低，但 MACD 面积缩小
        price_condition = same_bis[0]["end_price"] < same_bis[1]["end_price"]
        area_condition = areas[0] < areas[1] * 0.9  # 缩小 10% 以上
    else:
        # 顶背驰：价格更高，但 MACD 面积缩小
        price_condition = same_bis[0]["end_price"] > same_bis[1]["end_price"]
        area_condition = areas[0] < areas[1] * 0.9

    return price_condition and area_condition
