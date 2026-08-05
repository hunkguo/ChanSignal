"""
笔划分模块 — 连接相邻顶底分型，构成笔
"""
import pandas as pd
from typing import List, Dict, Optional
from config import MIN_BI_LENGTH


def divide_bi(df: pd.DataFrame,
              min_bi_length: int = MIN_BI_LENGTH) -> List[Dict]:
    """从包含分型的 K 线 DataFrame 中划分笔

    算法：
      1. 获取所有分型（顶/底交替）
      2. 从第一个分型开始，找到下一个相反类型的分型
      3. 两分型之间跨越至少 min_bi_length 根 K 线
      4. 依次连接，构成笔序列

    参数
    ----------
    df : DataFrame
        必须包含 fractal, fractal_value, date, high, low 列
    min_bi_length : int
        一笔至少跨越的 K 线数

    返回
    -------
    List[Dict]
        每个元素: {start_index, end_index, start_date, end_date,
                   start_price, end_price, bi_type: "up"|"down",
                   high, low, strength}
    """
    if df is None or len(df) < 3:
        return []

    # 1. 提取所有分型
    fractal_rows = df[df["fractal"].notna()].copy()
    if len(fractal_rows) < 2:
        return []

    # 2. 按 index 排序
    fractal_rows = fractal_rows.sort_index()

    # 3. 筛选交替顶底分型
    bi_list = []
    prev_fractal = None

    def _fractal_meta(idx, row) -> Dict:
        raw_index = row.get("fractal_raw_index", idx)
        if pd.isna(raw_index):
            raw_index = idx
        date_value = row.get("fractal_date", row["date"])
        if date_value is None or pd.isna(date_value):
            date_value = row["date"]
        return {
            "index": idx,
            "raw_index": int(raw_index),
            "date": date_value,
            "price": row["fractal_value"],
            "type": row["fractal"],
        }

    for idx, row in fractal_rows.iterrows():
        current_type = row["fractal"]
        current_price = row["fractal_value"]
        current_fractal = _fractal_meta(idx, row)

        if prev_fractal is None:
            prev_fractal = current_fractal
            continue

        # 必须交替
        if current_type == prev_fractal["type"]:
            # 同向分型：取更极端的那个
            if (current_type == "top" and current_price > prev_fractal["price"]) \
               or (current_type == "bottom" and current_price < prev_fractal["price"]):
                prev_fractal = current_fractal
            continue

        # 检查是否满足最小 K 线数
        kline_count = abs(idx - prev_fractal["index"])
        if kline_count < min_bi_length:
            # 不满足长度，保留前一个分型继续
            continue

        # 构成一笔
        bi_type = "up" if current_type == "top" else "down"
        start_idx = prev_fractal["index"]
        end_idx = idx

        # 区间的最高最低
        segment = df.loc[start_idx:end_idx]
        high = segment["high"].max()
        low = segment["low"].min()

        bi_list.append({
            "start_index": start_idx,
            "end_index": end_idx,
            "raw_start_index": prev_fractal["raw_index"],
            "raw_end_index": current_fractal["raw_index"],
            "start_date": prev_fractal["date"],
            "end_date": current_fractal["date"],
            "start_price": prev_fractal["price"],
            "end_price": current_price,
            "bi_type": bi_type,
            "high": high,
            "low": low,
            "strength": abs(current_price - prev_fractal["price"]),
        })

        prev_fractal = current_fractal

    return bi_list


def bi_to_dataframe(bi_list: List[Dict]) -> pd.DataFrame:
    """将笔列表转为 DataFrame（便于展示）"""
    if not bi_list:
        return pd.DataFrame(columns=["start_date", "end_date",
                                     "start_price", "end_price",
                                     "bi_type", "strength"])
    return pd.DataFrame(bi_list)
