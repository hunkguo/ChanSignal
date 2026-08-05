"""
缠论计算引擎 — 编排包含处理、分型、笔、线段、中枢、买卖点

Convenience wrapper: 接收 K 线 DataFrame，依次执行各步骤，
将结果放于成员变量，供 UI 读取。
"""
import pandas as pd
from typing import List, Dict, Optional

from engine.preprocess import process_inclusion
from engine.fractal import find_fractals, get_fractal_list
from engine.bi import divide_bi
from engine.xian_duan import divide_xian_duan
from engine.zhongshu import identify_zhongshu
from engine.signal import find_signals
from config import MIN_BI_LENGTH, ZHONGSHU_TOLERANCE


class ChanEngine:
    """缠论计算引擎

    用法
    -----
    engine = ChanEngine(df_raw)
    engine.run()
    print(engine.bi_list)
    print(engine.signals)
    """

    def __init__(self, kline_data: Optional[pd.DataFrame] = None):
        # ── 输入 ──
        self.raw: Optional[pd.DataFrame] = kline_data

        # ── 中间结果 ──
        self.klines_processed: Optional[pd.DataFrame] = None  # 包含处理后的 K 线
        self.klines_with_fractal: Optional[pd.DataFrame] = None  # 带分型的 K 线
        self.fractals: List[Dict] = []   # 分型列表
        self.bi_list: List[Dict] = []     # 笔列表
        self.xian_duan_list: List[Dict] = []  # 线段列表
        self.zhongshu_list: List[Dict] = []   # 中枢列表
        self.signals: List[Dict] = []   # 买卖点信号

        # ── 参数 ──
        self.min_bi_length = MIN_BI_LENGTH
        self.zs_tolerance = ZHONGSHU_TOLERANCE

    def set_data(self, kline_data: pd.DataFrame):
        """设置（或更新）K 线数据"""
        self.raw = kline_data.copy() if kline_data is not None else None

    def run(self):
        """执行全部缠论分解流程"""
        if self.raw is None or len(self.raw) < 5:
            self._clear_results()
            return

        # 1. 包含处理
        self.klines_processed = process_inclusion(self.raw)

        if len(self.klines_processed) < 3:
            self._clear_results()
            return

        # 2. 分型识别
        self.klines_with_fractal = find_fractals(self.klines_processed)
        self.fractals = get_fractal_list(self.klines_with_fractal)

        # 3. 笔划分
        self.bi_list = divide_bi(self.klines_with_fractal,
                                 min_bi_length=self.min_bi_length)

        # 4. 线段划分（简化）
        self.xian_duan_list = divide_xian_duan(self.bi_list)

        # 5. 中枢识别
        self.zhongshu_list = identify_zhongshu(self.bi_list,
                                               tolerance=self.zs_tolerance)

        # 6. 买卖点判定
        self.signals = find_signals(
            self.raw, self.klines_with_fractal,
            self.bi_list, self.zhongshu_list,
            min_bi_length=self.min_bi_length,
            tolerance=self.zs_tolerance,
        )

    def _clear_results(self):
        """清空所有结果"""
        self.klines_processed = None
        self.klines_with_fractal = None
        self.fractals = []
        self.bi_list = []
        self.xian_duan_list = []
        self.zhongshu_list = []
        self.signals = []

    # ── 便捷方法 ──

    def get_signals_dataframe(self) -> pd.DataFrame:
        """获取买卖点信号的 DataFrame 视图"""
        if not self.signals:
            return pd.DataFrame(columns=[
                "date", "price", "signal_type", "level",
                "description", "confidence",
            ])
        df = pd.DataFrame(self.signals)
        for c in ["date", "price", "signal_type", "level",
                  "description", "confidence"]:
            if c not in df.columns:
                df[c] = ""
        return df

    @property
    def has_data(self) -> bool:
        """是否有数据"""
        return self.raw is not None and len(self.raw) > 0