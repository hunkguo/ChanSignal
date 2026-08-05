"""
中枢识别模块 — 寻找笔序列中的重叠区间（中枢）
"""
from typing import List, Dict, Optional, Tuple
from config import ZHONGSHU_TOLERANCE


def identify_zhongshu(bi_list: List[Dict],
                      tolerance: float = ZHONGSHU_TOLERANCE) -> List[Dict]:
    """在笔序列中识别中枢

    中枢定义（标准）：
      连续三段次级别走势（此处简化为连续三笔）的重叠区间。
      重叠区间 = max(三笔最低点中的最低值) 到 min(三笔最高点中的最高值)

    算法（滑动窗口）：
      1. 从第一笔开始，取连续三笔
      2. 计算三笔的重叠区间 [max(low), min(high)]
      3. 若 max(low) < min(high)（有重叠），则构成中枢
      4. 窗口后移一笔继续扫描，合并重叠的中枢

    参数
    ----------
    bi_list : List[Dict]
        笔列表（已按时间排序）
    tolerance : float
        价格重叠容忍度（比例），0.01=1%

    返回
    -------
    List[Dict]
        每个元素: {start_bi_index, end_bi_index,
                   zs_high, zs_low, zs_mid,
                   start_date, end_date, bi_count}
    """
    if not bi_list or len(bi_list) < 3:
        return []

    zhongshu_list = []

    # 滑动窗口扫描
    i = 0
    while i <= len(bi_list) - 3:
        three_bis = bi_list[i: i + 3]

        # 计算三笔的最低点和最高点
        lows = [b["low"] for b in three_bis]
        highs = [b["high"] for b in three_bis]

        zs_low = max(lows)   # 三笔最低点中的最高值 = 中枢下沿
        zs_high = min(highs)  # 三笔最高点中的最低值 = 中枢上沿

        # 检查是否有效重叠
        if zs_low < zs_high * (1 - tolerance):
            # 有效中枢
            zs_mid = (zs_low + zs_high) / 2

            # 尝试向后延伸中枢（加入更多笔）
            j = i + 3
            while j < len(bi_list):
                bi = bi_list[j]
                bi_low = bi["low"]
                bi_high = bi["high"]

                # 检查该笔是否与中枢有重叠
                # 公式：笔的低点 < 中枢上沿 且 笔的高点 > 中枢下沿
                if bi_low < zs_high and bi_high > zs_low:
                    # 该笔属于中枢区间，延伸
                    j += 1
                    # 中枢区间不变（用原来的三笔确定的区间）
                else:
                    break

            # 记录中枢
            zhongshu_list.append({
                "start_bi_index": i,
                "end_bi_index": j - 1,
                "start_date": bi_list[i]["start_date"],
                "end_date": bi_list[j - 1]["end_date"],
                "zs_high": zs_high,
                "zs_low": zs_low,
                "zs_mid": zs_mid,
                "bi_count": j - i,
            })

            i = j  # 跳到中枢结束位置之后
        else:
            i += 1

    return zhongshu_list


def check_in_zhongshu(price: float, zs: Dict) -> bool:
    """检查价格是否在中枢区间内"""
    if zs is None:
        return False
    return zs["zs_low"] <= price <= zs["zs_high"]


def find_latest_zhongshu(zhongshu_list: List[Dict],
                         up_trend: bool = True) -> Optional[Dict]:
    """找到最近一个中枢（上涨趋势找最后一个，下跌趋势找第一个）

    参数
    ----------
    zhongshu_list : List[Dict]
    up_trend : bool
        True=上涨趋势，取最后一个；False=下跌趋势，取第一个

    返回
    -------
    Dict or None
    """
    if not zhongshu_list:
        return None
    return zhongshu_list[-1] if up_trend else zhongshu_list[0]