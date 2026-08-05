"""
数据获取模块 — 封装 pytdx，获取 A 股 K 线数据
"""
import os
import pandas as pd
import numpy as np
from typing import Optional, List, Tuple
from pytdx.hq import TdxHq_API
from config import (
    TDX_IP, TDX_PORT, KLINE_COUNT,
    KLINE_CACHE_DIR, STOCK_LIST_CACHE_PATH,
)


STOCK_LIST_PAGE_SIZE = 1000
MARKET_SZ = 0
MARKET_SH = 1

SH_A_STOCK_PREFIXES = ("600", "601", "603", "605", "688", "689")
SZ_A_STOCK_PREFIXES = (
    "000", "001", "002", "003", "300", "301",
    # 北交所/新三板代码在部分通达信服务器会出现在深圳市场。
    "430", "831", "832", "833", "834", "835", "836", "837", "838",
    "839", "870", "871", "872", "873", "874", "875", "876", "877",
    "878", "879", "920",
)
EXCLUDED_NAME_KEYWORDS = (
    "指数", "ETF", "基金", "债", "转债", "逆回购", "国债", "货币",
    "LOF", "REIT",
)


# ── 股票代码前缀映射（A股） ──
def _code_to_full(code: str) -> Tuple[str, int]:
    """将六位股票代码转为 pytdx 内部格式
    返回 (完整代码, 市场代码: 0=深圳, 1=上海)
    """
    code = code.strip()
    if code.startswith(("6", "9")):
        return code, 1  # 上海
    elif code.startswith(("0", "3")):
        return code, 0  # 深圳
    elif code.startswith(("4", "8")):
        return code, 0  # 北京/三板
    else:
        return code, 1


def _market_to_exchange(market: int) -> str:
    return "SH" if market == MARKET_SH else "SZ"


def _is_common_a_stock(code: str, name: str, market: int) -> bool:
    """过滤通达信列表中的指数、ETF、债券等非普通股票品种。"""
    code = str(code).zfill(6)
    name = (name or "").strip().upper()

    if len(code) != 6 or not code.isdigit():
        return False
    if any(keyword.upper() in name for keyword in EXCLUDED_NAME_KEYWORDS):
        return False
    if market == MARKET_SH:
        return code.startswith(SH_A_STOCK_PREFIXES)
    if market == MARKET_SZ:
        return code.startswith(SZ_A_STOCK_PREFIXES)
    return False


def _normalize_code(code: str) -> str:
    return str(code).strip().zfill(6)


class DataFetcher:
    """通过 pytdx 获取股票行情数据的封装类"""

    # ── 实测可用的服务器列表（2024-2026） ──
    DEFAULT_SERVERS = [
        ("119.6.200.40", 7709),
        ("182.140.139.191", 7709),
        ("218.200.222.134", 7709),
        ("182.150.28.166", 7709),
        ("119.147.212.81", 7709),
        ("112.74.142.218", 7709),
    ]

    def __init__(self, ip: str = TDX_IP, port: int = TDX_PORT):
        self.ip = ip
        self.port = port
        self.api: Optional[TdxHq_API] = None
        self._connected = False
        # 内存缓存: { (code, category) -> DataFrame }
        self._cache: dict = {}
        self._stock_list_cache: Optional[pd.DataFrame] = None

    # ────────── 离线缓存 ──────────

    def _kline_cache_path(self, code: str, category: int) -> str:
        code = _normalize_code(code)
        return os.path.join(KLINE_CACHE_DIR, str(category), f"{code}.csv")

    def _load_kline_cache(self, code: str, category: int) -> pd.DataFrame:
        path = self._kline_cache_path(code, category)
        if not os.path.isfile(path):
            return pd.DataFrame(columns=[
                "date", "open", "close", "high", "low", "vol", "amount"
            ])
        try:
            df = pd.read_csv(path, encoding="utf-8-sig")
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], errors="coerce")
                df = df.dropna(subset=["date"])
            for c in ("open", "close", "high", "low", "vol", "amount"):
                if c in df.columns:
                    df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
                else:
                    df[c] = 0.0
            df = df[["date", "open", "close", "high", "low", "vol", "amount"]]
            df = df.drop_duplicates(subset=["date"], keep="last")
            df = df.sort_values("date").reset_index(drop=True)
            return df
        except Exception:
            return pd.DataFrame(columns=[
                "date", "open", "close", "high", "low", "vol", "amount"
            ])

    def _save_kline_cache(self, code: str, category: int, df: pd.DataFrame):
        if df is None or df.empty:
            return
        path = self._kline_cache_path(code, category)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out = df.copy()
        out = out.drop_duplicates(subset=["date"], keep="last")
        out = out.sort_values("date").reset_index(drop=True)
        out.to_csv(path, index=False, encoding="utf-8-sig")

    def _load_stock_list_cache(self) -> pd.DataFrame:
        if not os.path.isfile(STOCK_LIST_CACHE_PATH):
            return pd.DataFrame(columns=["code", "name", "market", "exchange"])
        try:
            df = pd.read_csv(STOCK_LIST_CACHE_PATH, dtype={"code": str},
                             encoding="utf-8-sig")
            for col in ("code", "name", "market", "exchange"):
                if col not in df.columns:
                    df[col] = ""
            df["code"] = df["code"].astype(str).str.zfill(6)
            df["market"] = pd.to_numeric(df["market"], errors="coerce").fillna(0).astype(int)
            return df[["code", "name", "market", "exchange"]].drop_duplicates(
                subset=["code", "market"], keep="first"
            ).reset_index(drop=True)
        except Exception:
            return pd.DataFrame(columns=["code", "name", "market", "exchange"])

    def _save_stock_list_cache(self, df: pd.DataFrame):
        if df is None or df.empty:
            return
        os.makedirs(os.path.dirname(STOCK_LIST_CACHE_PATH), exist_ok=True)
        df.to_csv(STOCK_LIST_CACHE_PATH, index=False, encoding="utf-8-sig")

    # ────────── 连接管理 ──────────

    def connect(self) -> bool:
        """连接到通达信服务器，失败时尝试备用服务器

        pytdx 的 connect() 成功时返回 API 实例本身（truthy），
        失败则返回 falsy 值。没有 is_connected() 方法。
        我们通过 try-get数据 来验证连接是否真正可用。
        """
        candidates = [(self.ip, self.port)] + self.DEFAULT_SERVERS
        seen = set()
        for ip, port in candidates:
            key = (ip, port)
            if key in seen:
                continue
            seen.add(key)
            try:
                if self.api is not None:
                    try:
                        self.api.disconnect()
                    except Exception:
                        pass
                api = TdxHq_API()
                result = api.connect(ip, port, time_out=3)
                if not result:
                    continue  # connect() 返回了 falsy 值

                # 真正验证：尝试获取一条数据确认连接可用
                try:
                    test_bars = api.get_security_bars(9, 0, "000001", 0, 1)
                    if test_bars is None:
                        api.disconnect()
                        continue
                except Exception:
                    api.disconnect()
                    continue

                self.api = api
                self.ip = ip
                self.port = port
                self._connected = True
                return True
            except Exception:
                continue
        self._connected = False
        return False

    def disconnect(self):
        """断开连接"""
        if self.api is not None:
            try:
                self.api.disconnect()
            except Exception:
                pass
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    # ────────── 数据获取 ──────────

    def get_kline(self, code: str, start: int = 0,
                  count: int = KLINE_COUNT,
                  category: int = 9,
                  force_download: bool = False) -> pd.DataFrame:
        """获取 K 线数据

        参数
        ----------
        code : str
            6 位股票代码，如 '000001'
        start : int
            起始位置，0 表示最新
        count : int
            请求的 K 线条数（最大 800 左右）
        category : int
            9=日线, 7=周线, 5=30分钟, 6=60分钟
        force_download : bool
            True 时忽略离线缓存，强制请求服务器

        返回
        -------
        DataFrame
            列: date, open, close, high, low, vol, amount
        """
        code = _normalize_code(code)
        full_code, market = _code_to_full(code)

        cache_key = (code, category)
        if start == 0 and not force_download and cache_key in self._cache:
            cached = self._cache[cache_key]
            if len(cached) >= count:
                return cached.iloc[-count:].copy()

        disk_cached = pd.DataFrame()
        if start == 0 and not force_download:
            disk_cached = self._load_kline_cache(code, category)
            if not disk_cached.empty:
                self._cache[cache_key] = disk_cached.copy()
                if len(disk_cached) >= count:
                    return disk_cached.iloc[-count:].copy()

        if not self._connected:
            if not self.connect():
                if not disk_cached.empty:
                    return disk_cached.iloc[-count:].copy()
                raise ConnectionError("无法连接到通达信服务器，且未找到可用离线数据")

        try:
            bars = self.api.get_security_bars(category, market,
                                              full_code, start, count)
        except Exception as e:
            # 连接可能已断开，尝试重连
            self._connected = False
            if self.connect():
                bars = self.api.get_security_bars(category, market,
                                                  full_code, start, count)
            elif not disk_cached.empty:
                return disk_cached.iloc[-count:].copy()
            else:
                raise RuntimeError(f"获取 K 线失败且无法重连: {e}") from e

        if bars is None or len(bars) == 0:
            if not disk_cached.empty:
                return disk_cached.iloc[-count:].copy()
            return pd.DataFrame(columns=[
                "date", "open", "close", "high", "low", "vol", "amount"
            ])

        # 转为 DataFrame
        df = pd.DataFrame(bars)
        if "year" in df.columns:
            df["date"] = pd.to_datetime(
                df[["year", "month", "day"]].astype(str).agg("-".join, axis=1)
            )
        elif "datetime" in df.columns:
            df["date"] = pd.to_datetime(df["datetime"])

        cols = {"open", "close", "high", "low", "vol", "amount"}
        for c in cols:
            if c not in df.columns:
                df[c] = 0.0

        df = df[["date", "open", "close", "high", "low", "vol", "amount"]].copy()
        df.sort_values("date", ascending=True, inplace=True)
        df.reset_index(drop=True, inplace=True)

        if start == 0:
            existing = self._load_kline_cache(code, category)
            if not existing.empty:
                df = pd.concat([existing, df], ignore_index=True)
                df = df.drop_duplicates(subset=["date"], keep="last")
                df = df.sort_values("date").reset_index(drop=True)
            self._save_kline_cache(code, category, df)
            self._cache[cache_key] = df.copy()
            return df.iloc[-count:].copy()

        return df

    def get_stock_list(self, stock_only: bool = True,
                       use_cache: bool = True) -> pd.DataFrame:
        """获取全部 A 股股票列表。

        pytdx 的 get_security_list(market, start) 是分页接口，单次只能
        返回一段证券列表；必须先取 get_security_count() 再按 offset 拉取，
        否则只能拿到每个市场第一页。
        """
        if use_cache and self._stock_list_cache is not None:
            return self._stock_list_cache.copy()

        if use_cache:
            disk_cached = self._load_stock_list_cache()
            if not disk_cached.empty:
                self._stock_list_cache = disk_cached.copy()
                return disk_cached.copy()
        else:
            disk_cached = self._load_stock_list_cache()

        if not self._connected and not self.connect():
            if not disk_cached.empty:
                return disk_cached.copy()
            raise ConnectionError("无法连接到通达信服务器，且未找到可用离线股票列表")

        rows = []
        for market in (MARKET_SZ, MARKET_SH):
            try:
                total_count = self.api.get_security_count(market)
            except Exception:
                total_count = None

            try:
                if total_count:
                    offsets = range(0, int(total_count), STOCK_LIST_PAGE_SIZE)
                else:
                    offsets = range(0, STOCK_LIST_PAGE_SIZE * 40, STOCK_LIST_PAGE_SIZE)

                for offset in offsets:
                    stocks = self.api.get_security_list(market, offset)
                    if not stocks:
                        continue

                    for item in stocks:
                        code = str(item.get("code", "")).zfill(6)
                        name = (item.get("name") or "").strip()
                        if stock_only and not _is_common_a_stock(code, name, market):
                            continue
                        rows.append({
                            "code": code,
                            "name": name,
                            "market": market,
                            "exchange": _market_to_exchange(market),
                        })
            except Exception:
                continue

        if not rows:
            return pd.DataFrame(columns=["code", "name", "market", "exchange"])

        df = pd.DataFrame(rows, columns=["code", "name", "market", "exchange"])
        df = df.drop_duplicates(subset=["code", "market"], keep="first")
        df = df.sort_values(["market", "code"], ascending=[True, True])
        df = df.reset_index(drop=True)
        self._stock_list_cache = df.copy()
        self._save_stock_list_cache(df)
        return df

    def refresh(self, code: str, category: int = 9) -> pd.DataFrame:
        """强制刷新（清缓存 + 重新获取）"""
        cache_key = (code, category)
        self._cache.pop(cache_key, None)
        # 强制重连
        self._connected = False
        return self.get_kline(code, start=0, count=KLINE_COUNT,
                              category=category, force_download=True)

    def clear_cache(self):
        """清空所有缓存"""
        self._cache.clear()
        self._stock_list_cache = None
