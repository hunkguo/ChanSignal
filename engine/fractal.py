"""
分型识别模块 — 识别 K 线序列中的顶分型和底分型
"""
import pandas as pd
import numpy as np
from typing import List, Dict, Optional


def find_fractals(klines: pd.DataFrame) -> pd.DataFrame:
    """在标准 K 线序列中识别顶分型和底分型

    分型定义（严格）：
      - 顶分型：连续三根 K 线，中间 K 线的最高价 > 左右两根的最高价
                且中间 K 线的最低价 > 左右两根的最低价（非包含关系）
      - 底分型：连续三根 K 线，中间 K 线的最低价 < 左右两根的最低价
                且中间 K 线的最高价 < 左右两根的最高价

    参数
    ----------
    klines : DataFrame
        必须包含 high, low 列，已做完包含处理

    返回
    -------
    DataFrame
        新增列:
          - fractal: "top" / "bottom" / None
          - fractal_value: 分型价格（顶分型=high，底分型=low）
    """
    if klines is None or len(klines) < 3:
        df = klines.copy() if klines is not None else pd.DataFrame()
        df["fractal"] = None
        df["fractal_value"] = np.nan
        df["fractal_raw_index"] = np.nan
        df["fractal_date"] = None
        return df

    df = klines.copy().reset_index(drop=True)
    df["fractal"] = None
    df["fractal_value"] = np.nan
    df["fractal_raw_index"] = np.nan
    df["fractal_date"] = None
    n = len(df)

    for i in range(1, n - 1):
        h_prev, h_cur, h_next = df.loc[i - 1, "high"], df.loc[i, "high"], df.loc[i + 1, "high"]
        l_prev, l_cur, l_next = df.loc[i - 1, "low"], df.loc[i, "low"], df.loc[i + 1, "low"]

        # --- 顶分型 ---
        # 条件：中间 high 最高，且中间 low 也最高（或至少不低）
        if (h_cur > h_prev and h_cur > h_next
                and l_cur > l_prev and l_cur > l_next):
            df.loc[i, "fractal"] = "top"
            df.loc[i, "fractal_value"] = h_cur
            df.loc[i, "fractal_raw_index"] = int(df.loc[i, "high_raw_index"]) \
                if "high_raw_index" in df.columns else i
            df.loc[i, "fractal_date"] = df.loc[i, "high_date"] \
                if "high_date" in df.columns else df.loc[i, "date"]

        # --- 底分型 ---
        # 条件：中间 low 最低，且中间 high 也最低（或至少不高）
        elif (l_cur < l_prev and l_cur < l_next
              and h_cur < h_prev and h_cur < h_next):
            df.loc[i, "fractal"] = "bottom"
            df.loc[i, "fractal_value"] = l_cur
            df.loc[i, "fractal_raw_index"] = int(df.loc[i, "low_raw_index"]) \
                if "low_raw_index" in df.columns else i
            df.loc[i, "fractal_date"] = df.loc[i, "low_date"] \
                if "low_date" in df.columns else df.loc[i, "date"]

    return df


def get_fractal_list(df: pd.DataFrame) -> List[Dict]:
    """从 DataFrame 中提取分型列表（只保留分型所在行）

    返回
    -------
    List[Dict]
        每个元素: {index, date, price, fractal_type}
    """
    fractals = df[df["fractal"].notna()].copy()
    result = []
    for _, row in fractals.iterrows():
        result.append({
            "index": int(row.name),
            "date": row.get("fractal_date", row["date"]),
            "price": row["fractal_value"],
            "fractal_type": row["fractal"],
            "raw_index": int(row.get("fractal_raw_index", row.name)),
        })
    return result
