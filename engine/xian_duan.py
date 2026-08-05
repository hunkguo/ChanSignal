"""
线段划分模块 — 基于笔序列划分线段（简化版）

简化策略：连续同向笔构成一个线段段。
更严格的线段需要特征序列处理，此处为工程简化。
"""
import pandas as pd
from typing import List, Dict


def divide_xian_duan(bi_list: List[Dict]) -> List[Dict]:
    """将笔序列合并为线段（简化版）

    算法：
      - 遍历笔序列，连续同向的笔合并为一个线段
      - 当出现反向笔时，结束当前线段，开启新线段

    参数
    ----------
    bi_list : List[Dict]
        笔列表（已按时间排序）

    返回
    -------
    List[Dict]
        每个元素: {start_index, end_index, start_date, end_date,
                   start_price, end_price, xd_type: "up"|"down"}
    """
    if not bi_list:
        return []

    segments = []
    current_seg = {
        "start_index": bi_list[0]["start_index"],
        "end_index": bi_list[0]["end_index"],
        "start_date": bi_list[0]["start_date"],
        "end_date": bi_list[0]["end_date"],
        "start_price": bi_list[0]["start_price"],
        "end_price": bi_list[0]["end_price"],
        "xd_type": bi_list[0]["bi_type"],
    }

    for bi in bi_list[1:]:
        if bi["bi_type"] == current_seg["xd_type"]:
            # 同向，延长当前线段
            current_seg["end_index"] = bi["end_index"]
            current_seg["end_date"] = bi["end_date"]
            current_seg["end_price"] = bi["end_price"]
        else:
            # 反向，结束当前线段，开启新线段
            segments.append(current_seg)
            current_seg = {
                "start_index": bi["start_index"],
                "end_index": bi["end_index"],
                "start_date": bi["start_date"],
                "end_date": bi["end_date"],
                "start_price": bi["start_price"],
                "end_price": bi["end_price"],
                "xd_type": bi["bi_type"],
            }

    segments.append(current_seg)
    return segments