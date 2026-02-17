from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


TrendDirection = Literal["up", "down", "sideways"]


@dataclass
class TrendResult:
    direction: TrendDirection
    slope: float
    r2: float
    days: int
    close_start: float
    close_end: float

    def to_human_readable(self) -> str:
        direction_map = {
            "up": "上涨趋势",
            "down": "下跌趋势",
            "sideways": "震荡/横盘",
        }
        desc = direction_map[self.direction]
        return (
            f"最近 {self.days} 个交易日判断为：{desc}\n"
            f"- 回归斜率: {self.slope:.4f}\n"
            f"- 拟合优度 R²: {self.r2:.4f}\n"
            f"- 起始收盘价: {self.close_start:.2f}\n"
            f"- 最新收盘价: {self.close_end:.2f}"
        )


def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    在行情数据上添加常用技术指标（简单移动平均线）。

    会新增以下列：
    - ma5, ma10, ma20, ma30
    """
    out = df.copy()
    if "close" not in out.columns:
        raise ValueError("DataFrame 中缺少 'close' 列，无法计算技术指标。")

    for window in (5, 10, 20, 30):
        out[f"ma{window}"] = out["close"].rolling(window=window).mean()

    return out


def _linear_trend_on_close(df: pd.DataFrame, window: int = 30) -> Optional[TrendResult]:
    """对最近 window 个交易日的收盘价做线性回归，估计趋势。"""
    if df.empty:
        return None

    # 只看最近 window 个点
    recent = df.tail(window)
    if len(recent) < 5:
        # 数据太少，没法判断
        return None

    y = recent["close"].values.astype(float)
    x = np.arange(len(y)).reshape(-1, 1)

    model = LinearRegression()
    model.fit(x, y)
    slope = float(model.coef_[0])
    r2 = float(model.score(x, y))

    close_start = float(y[0])
    close_end = float(y[-1])

    # 斜率和 R² 联合判断趋势强度
    # 这里给一个比较温和的经验阈值，你可以按需要再调整
    price_scale = close_start if close_start != 0 else max(close_end, 1.0)
    normalized_slope = slope / price_scale  # 单位变化比例

    direction: TrendDirection
    if normalized_slope > 0.003 and r2 > 0.3:
        direction = "up"
    elif normalized_slope < -0.003 and r2 > 0.3:
        direction = "down"
    else:
        direction = "sideways"

    return TrendResult(
        direction=direction,
        slope=slope,
        r2=r2,
        days=len(recent),
        close_start=close_start,
        close_end=close_end,
    )


def analyze_trend(df: pd.DataFrame, window: int = 30) -> TrendResult:
    """
    综合技术指标和线性回归，对近期趋势进行判断。

    当前版本主要基于收盘价的线性回归斜率和 R² 来判断：
    - 斜率 > 0 且 R² 较高：上涨
    - 斜率 < 0 且 R² 较高：下跌
    - 其他：震荡
    """
    if df.empty:
        raise ValueError("输入数据为空，无法分析趋势。")

    base = add_technical_indicators(df)
    lr_result = _linear_trend_on_close(base, window=window)
    if lr_result is None:
        raise ValueError("可用于回归的数据点太少，无法判断趋势。")

    return lr_result

