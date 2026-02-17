# -*- coding: utf-8 -*-
"""对历史 K 线做趋势分析，返回可序列化结果。"""
from typing import Dict, Any, Optional
import pandas as pd
import sys
from pathlib import Path

_root = Path(__file__).resolve().parent.parent.parent.parent
_parent = _root.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

try:
    from stock_trend.analysis import add_technical_indicators, analyze_trend, TrendResult
except ImportError:
    from analysis import add_technical_indicators, analyze_trend, TrendResult


def analyze_to_dict(df: pd.DataFrame, window: int = 30) -> Optional[Dict[str, Any]]:
    """对 close 序列做趋势分析，返回可 JSON 序列化的字典。"""
    if df.empty or "close" not in df.columns or len(df) < 5:
        return None
    try:
        with_ma = add_technical_indicators(df)
        result: TrendResult = analyze_trend(with_ma, window=window)
        return {
            "direction": result.direction,
            "direction_cn": {"up": "上涨趋势", "down": "下跌趋势", "sideways": "震荡/横盘"}[result.direction],
            "slope": result.slope,
            "r2": result.r2,
            "days": result.days,
            "close_start": result.close_start,
            "close_end": result.close_end,
            "description": result.to_human_readable(),
        }
    except Exception:
        return None


def history_for_chart(df: pd.DataFrame, limit: int = 60) -> list:
    """将 DataFrame 转为前端图表所需列表： [{ date, open, high, low, close, volume, ma5?, ma10? }, ...]。"""
    if df.empty:
        return []
    out = df.tail(limit)
    if "close" in out.columns and "ma5" not in out.columns:
        out = add_technical_indicators(out)
    records = []
    for date, row in out.iterrows():
        d = {
            "date": pd.Timestamp(date).strftime("%Y-%m-%d"),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row.get("volume", 0)),
        }
        for col in ("ma5", "ma10", "ma20", "ma30"):
            if col in row and pd.notna(row[col]):
                d[col] = float(row[col])
        records.append(d)
    return records
