# -*- coding: utf-8 -*-
"""从新浪获取实时与历史K线，并转换为分析用 DataFrame。"""
from typing import List, Dict, Any, Optional
import pandas as pd
import sys
from pathlib import Path

# 项目根目录 = stock_trend 所在目录；需将父目录加入 path 以便 import stock_trend
_root = Path(__file__).resolve().parent.parent.parent.parent  # backend/app/services -> 项目根 stock_trend
_parent = _root.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

try:
    from stock_trend.stock_data_api import StockDataAPI
except ImportError:
    from stock_data_api import StockDataAPI


def normalize_stock_code(code: str) -> str:
    """将 6 位数字代码转为新浪格式：6 -> sh, 0/3 -> sz。"""
    code = code.strip().lower()
    # 若已是 sh/sz 前缀则只统一小写
    if code.startswith(("sh", "sz")):
        return code
    if len(code) == 6 and code.isdigit():
        if code.startswith("6"):
            return f"sh{code}"
        if code.startswith(("0", "3")):
            return f"sz{code}"
    return code


def get_realtime(sina_api: StockDataAPI, code: str) -> List[Dict[str, Any]]:
    """获取单只股票新浪实时行情。"""
    normalized = normalize_stock_code(code)
    return sina_api.get_sina_stock_realtime([normalized])


def get_kline(sina_api: StockDataAPI, code: str, scale: str = "day", datalen: int = 120) -> List:
    """获取新浪 K 线；主接口无数据时尝试备用接口及 scale=30（日线另一种参数）。"""
    normalized = normalize_stock_code(code)
    kline = sina_api.get_kline_data(normalized, scale=scale, datalen=datalen)
    if not kline:
        kline = sina_api.get_kline_data_fallback(normalized, scale=scale, datalen=datalen)
    # 日线时部分新浪接口要求 scale=30 而非 day
    if not kline and scale == "day":
        kline = sina_api.get_kline_data(normalized, scale="30", datalen=datalen)
    if not kline and scale == "day":
        kline = sina_api.get_kline_data_fallback(normalized, scale="30", datalen=datalen)
    return kline or []


# 新浪 K 线字段：英文或中文
_KLINE_DAY_KEYS = ("day", "date", "日期")
_KLINE_OPEN_KEYS = ("open", "开盘")
_KLINE_HIGH_KEYS = ("high", "最高")
_KLINE_LOW_KEYS = ("low", "最低")
_KLINE_CLOSE_KEYS = ("close", "收盘")
_KLINE_VOL_KEYS = ("volume", "成交量")


def _get_first(d: dict, keys: tuple):
    for k in keys:
        if k in d and d[k] is not None and d[k] != "":
            return d[k]
    return None


def kline_to_dataframe(kline: List) -> pd.DataFrame:
    """
    将新浪 K 线列表转为 DataFrame，列：date, open, high, low, close, volume。
    支持英文/中文字段名，以及元素为 list 的格式 [day, open, high, low, close, volume]。
    """
    if not kline:
        return pd.DataFrame()

    rows = []
    for item in kline:
        if isinstance(item, (list, tuple)):
            # 顺序: day, open, high, low, close, volume (或类似)
            if len(item) >= 6:
                day, open_, high, low, close, vol = item[0], item[1], item[2], item[3], item[4], item[5]
            else:
                continue
        else:
            day = _get_first(item, _KLINE_DAY_KEYS)
            open_ = _get_first(item, _KLINE_OPEN_KEYS)
            high = _get_first(item, _KLINE_HIGH_KEYS)
            low = _get_first(item, _KLINE_LOW_KEYS)
            close = _get_first(item, _KLINE_CLOSE_KEYS)
            vol = _get_first(item, _KLINE_VOL_KEYS)
            if not day:
                continue
        try:
            open_ = float(open_) if open_ is not None else 0.0
            high = float(high) if high is not None else 0.0
            low = float(low) if low is not None else 0.0
            close = float(close) if close is not None else 0.0
            vol = float(vol) if vol is not None else 0.0
        except (TypeError, ValueError):
            continue
        rows.append({"date": str(day), "open": open_, "high": high, "low": low, "close": close, "volume": vol})

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    if df.empty:
        return pd.DataFrame()
    df.sort_values("date", inplace=True)
    df.set_index("date", inplace=True)
    return df
