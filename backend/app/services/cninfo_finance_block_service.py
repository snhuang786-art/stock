# -*- coding: utf-8 -*-
"""尝试从公开接口拉取大宗交易与主要财务指标，供巨潮公告栏目展示。失败时返回空，不影响主流程。"""
from typing import Dict, List, Any, Optional
import requests


def _normalize_code(code: str) -> str:
    code = (code or "").strip()
    if code.lower().startswith(("sh", "sz")):
        return code[2:].strip()
    return code[-6:] if len(code) >= 6 else code


def _eastmoney_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Referer": "https://data.eastmoney.com/",
    }


def fetch_block_trades(code: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    尝试拉取该股票大宗交易记录（近3年）。失败返回 []。
    数据来源尝试：东方财富数据中心等公开接口。
    """
    numeric = _normalize_code(code)
    if not numeric:
        return []
    out: List[Dict[str, Any]] = []
    try:
        url = (
            "https://datacenter-web.eastmoney.com/api/data/v1/get?"
            "sortColumns=TRADE_DATE&sortTypes=-1&pageSize=%d&pageNumber=1&"
            "reportName=RPT_BLOCKTRADE&columns=SECURITY_CODE,SECUABBR,TRADE_DATE,PRICE,DEAL_AMOUNT,DEAL_VOLUME,EXPLANATION&"
            "filter=(SECURITY_CODE=\"%s\")&source=WEB"
        ) % (limit, numeric)
        r = requests.get(url, headers=_eastmoney_headers(), timeout=10)
        if r.status_code != 200:
            return []
        data = r.json()
        if not data.get("success") or not data.get("result"):
            return []
        result = data.get("result") or {}
        rows = result.get("data") or []
        for row in rows:
            out.append({
                "date": (row.get("TRADE_DATE") or "")[:10],
                "price": row.get("PRICE"),
                "amount": row.get("DEAL_AMOUNT"),
                "volume": row.get("DEAL_VOLUME"),
                "explanation": row.get("EXPLANATION") or "",
            })
    except Exception:
        pass
    return out


def fetch_financial_summary(code: str) -> Dict[str, Any]:
    """
    尝试拉取该股票主要财务指标（近一期）。失败返回 {}。
    数据来源尝试：东方财富数据中心等公开接口。
    """
    numeric = _normalize_code(code)
    if not numeric:
        return {}
    out: Dict[str, Any] = {}
    try:
        url = (
            "https://datacenter-web.eastmoney.com/api/data/v1/get?"
            "reportName=RPT_LICO_FN_CPD&columns=SECURITY_CODE,UPDATE_DATE,EPS,NPE,NPA,ROE,NET_PROFIT_MARGIN&"
            "pageSize=1&pageNumber=1&filter=(SECURITY_CODE=\"%s\")&source=WEB"
        ) % numeric
        r = requests.get(url, headers=_eastmoney_headers(), timeout=10)
        if r.status_code != 200:
            return {}
        data = r.json()
        if not data.get("success") or not data.get("result"):
            return {}
        result = data.get("result") or {}
        rows = result.get("data") or []
        if not rows:
            return {}
        row = rows[0]
        out = {
            "update_date": (row.get("UPDATE_DATE") or "")[:10],
            "eps": row.get("EPS"),
            "pe": row.get("NPE"),
            "pb": row.get("NPA"),
            "roe": row.get("ROE"),
            "net_profit_margin": row.get("NET_PROFIT_MARGIN"),
        }
    except Exception:
        pass
    return out
