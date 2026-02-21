# -*- coding: utf-8 -*-
"""从东方财富获取板块资金流-行业资金流（今日/5日/10日）排行前10。"""
from typing import List, Dict, Any

import requests

# 行业板块：m:90+s:4（东方财富 dataapi/bkzj/getbkzj）
INDUSTRY_CODE = "m:90+s:4"
BASE_URL = "https://data.eastmoney.com/dataapi/bkzj/getbkzj"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://data.eastmoney.com/",
}

# key -> 返回字段名：今日 f62，5日 f164，10日 f174
KEY_TO_FIELD = {
    "f62": "f62",   # 今日主力净流入
    "f164": "f164", # 5日主力净流入
    "f174": "f174", # 10日主力净流入
}


def _request_top10(key: str) -> List[Dict[str, Any]]:
    """请求单次排行，取前10。key: f62=今日 f164=5日 f174=10日"""
    field = KEY_TO_FIELD.get(key, key)
    params = {"key": key, "code": INDUSTRY_CODE}
    try:
        r = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=15)
        r.raise_for_status()
        data = r.json()
    except Exception:
        return []
    if not data or data.get("rc") != 0 or not data.get("data"):
        return []
    raw_diff = data.get("data", {}).get("diff")
    if raw_diff is None:
        return []
    if isinstance(raw_diff, dict):
        diff = [raw_diff[str(k)] for k in sorted(int(x) for x in raw_diff.keys())]
    else:
        diff = list(raw_diff)
    out = []
    for i, row in enumerate(diff[:10], 1):
        out.append({
            "rank": i,
            "code": row.get("f12") or "",
            "name": row.get("f14") or "",
            "price": row.get("f2"),
            "net_inflow": row.get(field),
            "change_pct": row.get("f184"),
        })
    return out


def fetch_industry_fund_flow_top10() -> Dict[str, List[Dict[str, Any]]]:
    """
    获取行业资金流今日/5日/10日排行各前10。
    返回: { "today_top10": [...], "5day_top10": [...], "10day_top10": [...] }
    每项: rank, code, name, price, net_inflow, change_pct
    """
    return {
        "today_top10": _request_top10("f62"),
        "5day_top10": _request_top10("f164"),
        "10day_top10": _request_top10("f174"),
    }
