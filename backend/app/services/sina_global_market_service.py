# -*- coding: utf-8 -*-
"""从新浪 hq.sinajs.cn 获取欧美行情（欧洲指数/外汇 + 美国指数），及近5日收盘价。"""
import re
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests

# 欧洲：欧元美元、英国富时100、德国DAX、法国CAC、意大利富时MIB
EUROPE_LIST = "EURUSD,b_UKX,b_DAX,b_CAC,b_FTSEMIB"
# 美国：道琼斯、纳斯达克、标普500、道琼斯运输、纳斯达克100 等
US_LIST = "gb_dji,gb_ixic,gb_inx,hf_DJS,hf_NAS"
BASE_URL = "https://hq.sinajs.cn"
# 用于近5日收盘价展示的指数代码（与实时一致，便于按日期汇总）
EUROPE_INDEX_CODES = ["b_UKX", "b_DAX", "b_CAC", "b_FTSEMIB"]
US_INDEX_CODES = ["gb_dji", "gb_ixic", "gb_inx"]
# 代码 -> 展示名称（与实时行情名称一致）
CODE_TO_NAME: Dict[str, str] = {
    "b_UKX": "富时100指数",
    "b_DAX": "德国DAX指数",
    "b_CAC": "法国CAC40指数",
    "b_FTSEMIB": "富时意大利MIB指数",
    "gb_dji": "道琼斯",
    "gb_ixic": "纳斯达克",
    "gb_inx": "标普500指数",
}
# 新浪 K 线接口可能用不同 symbol，优先用此表（无则用原 code）
CODE_TO_KLINE_SYMBOL: Dict[str, str] = {
    "gb_dji": ".DJI",
    "gb_ixic": ".IXIC",
    "gb_inx": ".INX",
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://finance.sina.com.cn/",
}
SINA_KLINE_URL = "http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"


def _parse_sina_quote_line(line: str) -> Optional[Dict[str, Any]]:
    """
    解析新浪一行行情。
    欧洲/外汇（4 字段）：名称, 当前, 涨跌, 涨跌幅 → parts[0,1,2,3]。
    美国 gb_* / hf_*：名称, 当前指数, 涨跌幅, 时间, 涨跌值, ... → 取 0,1,2,4（名称, 指数, 涨跌幅%, 涨跌值）。
    """
    line = line.strip()
    match = re.match(r'var\s+hq_str_([a-zA-Z0-9_]+)="(.*)"', line)
    if not match:
        return None
    code = match.group(1)
    content = match.group(2).strip()
    if not content:
        return None
    parts = content.split(",")
    if len(parts) < 2:
        return None
    name = parts[0].strip()

    def _float(s: str):
        if not s:
            return None
        try:
            return float(s)
        except (ValueError, TypeError):
            return None

    # 美国指数：名称, 当前指数, 涨跌幅, 时间, 涨跌值, ...
    is_us_index = code.startswith("gb_") or code.startswith("hf_")
    if is_us_index and len(parts) >= 5:
        price = _float(parts[1])   # 当前指数 49395.1602
        change_pct = _float(parts[2])  # 涨跌幅 -0.54
        change = _float(parts[4])  # 涨跌值 -267.5000
    else:
        # 欧洲/外汇：名称, 当前, 涨跌, 涨跌幅
        price = _float(parts[1])
        change = _float(parts[2]) if len(parts) >= 3 else None
        change_pct = _float(parts[3]) if len(parts) >= 4 else None

    return {
        "code": code,
        "name": name or code,
        "price": price,
        "change": change,
        "change_pct": change_pct,
    }


def _fetch_quotes(list_param: str) -> List[Dict[str, Any]]:
    """请求一批代码，返回解析后的行情列表。"""
    url = f"{BASE_URL}/rn={int(time.time())}&list={list_param}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        r.encoding = "gb18030"
        text = r.text
    except Exception:
        return []
    results = []
    # 新浪可能一行多个 var hq_str_xxx="..."; 用分号分隔，先按行再按分号拆成单条
    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if "hq_str_" not in line or "=" not in line:
            continue
        for segment in line.split(";"):
            segment = segment.strip()
            if not segment or "hq_str_" not in segment:
                continue
            item = _parse_sina_quote_line(segment)
            if item:
                results.append(item)
    return results


# 欧洲列表中名称若为时间格式（如 09:43:01）视为无效，不展示
_TIME_NAME_PATTERN = re.compile(r"^\d{1,2}:\d{2}:\d{2}$")


def _fetch_sina_kline(symbol: str, datalen: int = 5) -> List[Dict[str, Any]]:
    """请求新浪日 K 线，取最近 datalen 条。支持 A 股、全球指数（如 .DJI）。"""
    encoded = quote(symbol, safe="")
    for scale in ("5", "1200", "240", "1"):
        url = f"{SINA_KLINE_URL}?symbol={encoded}&scale={scale}&ma=no&datalen={datalen}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            data = r.json()
        except Exception:
            continue
        if not isinstance(data, list) or len(data) < 1:
            continue
        first = data[0]
        day_key = "day" if "day" in first else "date"
        close_key = "close" if "close" in first else "c"
        day_val = (first.get(day_key) or "").strip()
        has_close = close_key in first and first.get(close_key) is not None
        # 有日期（8 位以上或含 -/）且有收盘即视为有效日线
        if has_close and (len(day_val) >= 6 or "-" in day_val or "/" in day_val):
            return data[:datalen]
        if has_close and len(data) >= 1:
            return data[:datalen]
    return []


# akshare 全球指数历史用名称（与 index_global_hist_em 的 symbol 一致）
AKSHARE_EM_SYMBOL: Dict[str, str] = {
    "b_UKX": "英国富时100",
    "b_DAX": "德国DAX30",
    "b_CAC": "法国CAC40",
    "b_FTSEMIB": "富时意大利MIB",
}


def _build_5day_by_date_akshare() -> List[Dict[str, Any]]:
    """用 akshare 拉取欧美指数近 5 个交易日收盘价，按日期汇总。"""
    by_date: Dict[str, Dict[str, float]] = defaultdict(dict)
    # 美国：index_us_stock_sina 返回 date, close，取最近 5 条
    us_sina_symbols = [(".DJI", "道琼斯"), (".IXIC", "纳斯达克"), (".INX", "标普500指数")]
    try:
        import akshare as ak
        for symbol, name in us_sina_symbols:
            df = ak.index_us_stock_sina(symbol=symbol)
            if df is not None and not df.empty and "date" in df.columns and "close" in df.columns:
                tail = df.tail(5)
                for _, row in tail.iterrows():
                    day = str(row.get("date", ""))[:10].strip()
                    if not day:
                        continue
                    try:
                        close = float(row.get("close", 0))
                    except (TypeError, ValueError):
                        continue
                    by_date[day][name] = close
        # 欧洲：index_global_hist_em(symbol=名称)，取最近 5 条
        for code, em_name in AKSHARE_EM_SYMBOL.items():
            name = CODE_TO_NAME.get(code, code)
            try:
                df = ak.index_global_hist_em(symbol=em_name)
            except Exception:
                continue
            if df is None or df.empty:
                continue
            # 列可能是 日期/最新价 或 date/close
            date_col = "日期" if "日期" in df.columns else "date"
            close_col = "最新价" if "最新价" in df.columns else "close"
            if date_col not in df.columns or close_col not in df.columns:
                continue
            tail = df.tail(5)
            for _, row in tail.iterrows():
                day = str(row.get(date_col, ""))[:10].strip()
                if not day:
                    continue
                try:
                    close = float(row.get(close_col, 0))
                except (TypeError, ValueError):
                    continue
                by_date[day][name] = close
    except Exception:
        pass
    if not by_date:
        return []
    dates_sorted = sorted(by_date.keys(), reverse=True)
    return [{"date": d, "closes": dict(by_date[d])} for d in dates_sorted]


def _build_5day_by_date() -> List[Dict[str, Any]]:
    """拉取欧美各指数近 5 日收盘价，按日期汇总为列表。先试 akshare，再试新浪 K 线。"""
    # 优先 akshare（美股指数 + 东财全球指数历史），能拿到多日
    out = _build_5day_by_date_akshare()
    if len(out) >= 2:
        return out
    # 否则新浪 K 线
    all_codes = EUROPE_INDEX_CODES + US_INDEX_CODES
    by_date: Dict[str, Dict[str, float]] = defaultdict(dict)
    for code in all_codes:
        kline_symbol = CODE_TO_KLINE_SYMBOL.get(code, code)
        kline = _fetch_sina_kline(kline_symbol, datalen=5)
        if not kline and kline_symbol != code:
            kline = _fetch_sina_kline(code, datalen=5)
        name = CODE_TO_NAME.get(code, code)
        day_key = "day" if kline and "day" in kline[0] else "date"
        close_key = "close" if kline and "close" in kline[0] else "c"
        for bar in kline:
            day = (bar.get(day_key) or "").strip()
            if not day:
                continue
            try:
                close = float(bar.get(close_key) or 0)
            except (TypeError, ValueError):
                continue
            by_date[day][name] = close
    dates_sorted = sorted(by_date.keys(), reverse=True)
    return [{"date": d, "closes": dict(by_date[d])} for d in dates_sorted]


def _realtime_to_one_day(
    europe: List[Dict[str, Any]], us: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """用当前行情拼出「今日」一条，当历史接口无数据时至少展示今日收盘（当前价）。"""
    from datetime import datetime
    today = datetime.now().strftime("%Y-%m-%d")
    closes: Dict[str, float] = {}
    for row in europe + us:
        name = (row.get("name") or "").strip()
        if not name or _TIME_NAME_PATTERN.match(name):
            continue
        p = row.get("price")
        if p is not None:
            try:
                closes[name] = float(p)
            except (TypeError, ValueError):
                pass
    if not closes:
        return []
    return [{"date": today, "closes": closes}]


def fetch_eu_us_market() -> Dict[str, Any]:
    """
    获取欧洲、美国当前行情，及近 5 日各大股指收盘价（按日期列表）。
    返回: { "europe": [...], "us": [...], "last_5_days": [ { "date": "2026-02-20", "closes": { "道琼斯": 49395, ... } }, ... ] }
    欧洲会过滤掉名称为时间格式的无效行。当日行情会写入数据库（有则更新）；近 5 日优先从数据库读取。
    """
    europe = _fetch_quotes(EUROPE_LIST)
    europe = [x for x in europe if not _TIME_NAME_PATTERN.match((x.get("name") or "").strip())]
    us = _fetch_quotes(US_LIST)
    # 当日数据写入数据库（定时任务也会写，这里每次请求也写一次便于及时更新）
    try:
        from backend.app.services.global_market_db_service import save_today as db_save_today
        db_save_today(europe, us)
    except Exception:
        pass
    # 近 5 日优先从数据库读取
    last_5_days: List[Dict[str, Any]] = []
    try:
        from backend.app.services.global_market_db_service import get_last_5_days as db_get_last_5_days
        last_5_days = db_get_last_5_days()
    except Exception:
        pass
    if not last_5_days:
        last_5_days = _realtime_to_one_day(europe, us)
    return {"europe": europe, "us": us, "last_5_days": last_5_days}
