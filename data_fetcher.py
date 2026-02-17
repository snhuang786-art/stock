import datetime as _dt
from typing import Optional

import akshare as ak
import pandas as pd


def _normalize_symbol(code: str) -> str:
    """
    将纯数字股票代码转换为 akshare 需要的带交易所前缀格式。

    经验规则（A 股常见情况）：
    - 以 6 开头：上交所 -> shXXXXXX
    - 以 0 或 3 开头：深交所 -> szXXXXXX
    其他情况暂时原样返回。
    """
    code = code.strip()
    if len(code) == 6 and code.isdigit():
        if code.startswith("6"):
            return f"sh{code}"
        elif code.startswith(("0", "3")):
            return f"sz{code}"
    return code


def get_stock_history(
    code: str,
    days: int = 60,
    adjust: str = "qfq",
    end_date: Optional[_dt.date] = None,
) -> pd.DataFrame:
    """
    获取 A 股某只股票最近 N 日的历史行情数据。

    参数：
    - code: 股票代码，如 "600519"、"000001" 或 "sh600519"
    - days: 获取最近多少个自然日范围内的数据（会自动映射到交易日）
    - adjust: 复权方式，akshare 接口常用 "qfq"（前复权）、"hfq"（后复权）、""（不复权）
    - end_date: 结束日期，默认今天

    返回：
    - DataFrame，索引为日期列（datetime），包含开盘价、收盘价、最高价、最低价、成交量等
    """
    symbol = _normalize_symbol(code)

    if end_date is None:
        end_date = _dt.date.today()

    start_date = end_date - _dt.timedelta(days=days * 2)

    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")

    df = ak.stock_zh_a_hist(
        symbol=symbol,
        period="daily",
        start_date=start_str,
        end_date=end_str,
        adjust=adjust,
    )

    if df is None or df.empty:
        raise ValueError(f"未能获取到股票 {code} 的历史数据，请检查代码是否正确。")

    # 统一列名（不同版本 akshare 可能略有差异，这里做一下兼容）
    rename_map = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
    }
    for cn, en in rename_map.items():
        if cn in df.columns:
            df.rename(columns={cn: en}, inplace=True)

    # 转换日期并按时间排序
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df.sort_values("date", inplace=True)
        df.set_index("date", inplace=True)

    # 只保留最近指定天数内的记录（按自然日过滤）
    cutoff = _dt.datetime.combine(end_date - _dt.timedelta(days=days), _dt.time.min)
    df = df[df.index >= cutoff]

    return df

