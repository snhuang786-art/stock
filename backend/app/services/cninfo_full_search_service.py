# -*- coding: utf-8 -*-
"""巨潮资讯网页拉取工具：从 fulltextSearch 与公告 API 按股票代码拉取并汇总公告。

- fetch_cninfo_by_stock_code(code, months=3)：通用方法，传入股票代码，汇总近 N 个月的
  交易/行情/大额交易/财务状况等，返回结构化数据供前端巨潮公告栏目展示。
- fetch_fulltext_search_info(code)：拉取 fulltextSearch 页面并解析摘要与分类片段。
"""
import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import requests
from bs4 import BeautifulSoup

# 巨潮公告 API 请求头（与 news_service 保持一致）
def _cninfo_api_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Referer": "http://www.cninfo.com.cn/",
        "Origin": "http://www.cninfo.com.cn",
    }


def _normalize_code(code: str) -> str:
    """提取纯数字股票代码。"""
    code = (code or "").strip()
    if code.lower().startswith(("sh", "sz")):
        return code[2:].strip()
    return code[-6:] if len(code) >= 6 else code


def _get_plate_column(code: str) -> tuple:
    """根据股票代码返回 (column, plate)。"""
    numeric = _normalize_code(code)
    if not numeric:
        return "sse", "sh"
    if numeric.startswith("6"):
        return "sse", "sh"
    if numeric.startswith(("0", "3")):
        return "szse", "sz"
    return "sse", "sh"


def _date_range(months: int) -> str:
    """返回近 months 个月的日期范围字符串，格式：YYYY-MM-DD~YYYY-MM-DD。"""
    end = datetime.now()
    start = end - timedelta(days=months * 31)
    return f"{start.strftime('%Y-%m-%d')}~{end.strftime('%Y-%m-%d')}"


def _start_date_last_year_nov19() -> str:
    """返回去年 11 月 19 日的日期字符串，用于「去年11月19日至今日」的公告范围。"""
    now = datetime.now()
    return f"{now.year - 1}-11-19"


def _date_range_last_nov19_to_today() -> str:
    """返回「去年11月19日~今日」的 API 日期范围字符串，格式 YYYY-MM-DD~YYYY-MM-DD。"""
    now = datetime.now()
    start = f"{now.year - 1}-11-19"
    end = now.strftime("%Y-%m-%d")
    return f"{start}~{end}"


def _parse_announcement_time(t: Any) -> str:
    """将公告时间转为 YYYY-MM-DD 字符串。支持毫秒时间戳或已有日期字符串。"""
    if t is None:
        return ""
    if isinstance(t, str):
        return t[:10]
    try:
        ts = int(t)
        if ts > 1e12:
            ts = ts // 1000
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    except (ValueError, OSError):
        return str(t)[:10]


# 公告标题关键词 -> 分类键
_CATEGORY_KEYWORDS = {
    "upcoming_trades": ["交易", "股份转让", "买卖", "收购", "重组", "并购", "权益变动"],
    "market_info": ["行情", "价格", "走势", "涨跌", "停牌", "复牌", "异动"],
    "large_trades": ["大额", "大宗交易", "大笔", "减持", "增持", "举牌"],
    "financial_status": ["财务", "报告", "披露", "年度报告", "季度报告", "业绩", "利润", "营收", "审计"],
}


def _categorize_announcement(title: str) -> str:
    """根据标题将公告归入某一类，返回分类键或空字符串。"""
    if not title:
        return ""
    t = title.strip()
    for key, kws in _CATEGORY_KEYWORDS.items():
        if any(k in t for k in kws):
            return key
    return "other"


def _parse_one_announcement(a: dict, cutoff_start: str) -> Optional[Dict[str, Any]]:
    """解析单条公告，若日期早于 cutoff_start 返回 None，否则返回 {title, date, url, category}。"""
    title = (a.get("announcementTitle") or a.get("title") or "").strip()
    if not title:
        return None
    adj = (a.get("adjunctUrl") or "").strip()
    if adj and not adj.startswith("http"):
        adj = "http://static.cninfo.com.cn/" + adj
    ann_id = a.get("announcementId") or ""
    if not adj and ann_id:
        adj = f"http://www.cninfo.com.cn/new/disclosure/detail?announcementId={ann_id}"
    ann_date = _parse_announcement_time(a.get("announcementTime"))
    if ann_date and ann_date < cutoff_start:
        return None
    return {
        "title": title,
        "date": ann_date,
        "url": adj or "http://www.cninfo.com.cn",
        "category": _categorize_announcement(title),
    }


def _build_announcement_payload(
    code: str, page_num: int, page_size: int, column: str, plate: str, se_date: Optional[str] = None
) -> dict:
    """构造 hisAnnouncement 请求体。不传 category 以获取全部公告类型（与 fulltextSearch 页「包含关键词的搜索结果」一致）。"""
    numeric = _normalize_code(code)
    payload = {
        "pageNum": page_num,
        "pageSize": page_size,
        "column": column,
        "tabName": "fulltext",
        "plate": plate,
        "searchkey": numeric,
        "secid": "",
        "seccode": numeric,
        "trade": "",
    }
    if se_date:
        payload["seDate"] = se_date
    return payload


def fetch_cninfo_announcements_last_n_months(
    code: str, months: int = 3, page_size: int = 30, max_pages: int = 25
) -> List[Dict[str, Any]]:
    """
    从巨潮 hisAnnouncement 接口拉取公告（与 fulltextSearch 页 keyWord 查询一致）。
    不传 category 以包含全部类型：回购进展、董事会决议、控股股东增持、法律意见书等。
    日期范围：去年 11 月 19 日至今日；分页拉取多页。
    参考：https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord=600519
    """
    numeric = _normalize_code(code)
    if not numeric:
        return []
    column, plate = _get_plate_column(code)
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    cutoff_start = _start_date_last_year_nov19()
    out: List[Dict[str, Any]] = []
    seen_ids: set = set()
    try:
        for page_num in range(1, max_pages + 1):
            payload = _build_announcement_payload(code, page_num, page_size, column, plate, se_date=None)
            r = requests.post(url, headers=_cninfo_api_headers(), data=payload, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            if not isinstance(data, dict):
                break
            announcements = data.get("announcements") or []
            if not announcements:
                break
            page_before_cutoff = 0
            for a in announcements:
                ann_id = a.get("announcementId") or a.get("id") or ""
                if ann_id and ann_id in seen_ids:
                    continue
                parsed = _parse_one_announcement(a, cutoff_start)
                if parsed is None:
                    page_before_cutoff += 1
                    continue
                seen_ids.add(ann_id)
                out.append(parsed)
            if page_before_cutoff == len(announcements):
                break
            total_pages = data.get("totalpages") or 0
            if page_num >= total_pages:
                break
    except Exception:
        pass
    return out


def aggregate_by_category(announcements: List[Dict[str, Any]]) -> Dict[str, str]:
    """
    将公告列表按分类汇总为 交易/行情/大额交易/财务状况 四类文本。
    返回 fulltext 风格字典：upcoming_trades, market_info, large_trades, financial_status。
    """
    buckets = {
        "upcoming_trades": [],
        "market_info": [],
        "large_trades": [],
        "financial_status": [],
    }
    for a in announcements:
        cat = a.get("category") or _categorize_announcement(a.get("title") or "")
        if cat in buckets:
            buckets[cat].append(a)
    result = {}
    for key, items in buckets.items():
        lines = []
        for x in items[:15]:  # 每类最多 15 条
            d = x.get("date", "")
            t = x.get("title", "")
            u = x.get("url", "")
            lines.append(f"[{d}] {t}" + (f" {u}" if u else ""))
        result[key] = "\n".join(lines) if lines else ""
    return result


def fetch_cninfo_by_stock_code(code: str, months: int = 3) -> Dict[str, Any]:
    """
    通用方法：根据股票代码从巨潮拉取并汇总近 N 个月的相关信息。
    数据来源：fulltextSearch 关键词页 + hisAnnouncement 公告 API（按日期筛选）。
    汇总内容：交易/行情/大额交易/财务状况等，供前端巨潮公告栏目展示。

    Args:
        code: 股票代码，如 601012、sh601012、sz000001。
        months: 统计最近几个月，默认 3。
    Returns:
        dict:
            - summary: 页面摘要（来自 fulltext 页或公告列表摘要）
            - announcements: 近 N 个月公告列表 [{title, date, url, category}]
            - fulltext: { upcoming_trades, market_info, large_trades, financial_status }
            - search_url: 巨潮全文检索链接（keyWord=代码）
    """
    numeric = _normalize_code(code)
    search_url = f"https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord={numeric}"

    # 1) 近 N 个月公告（API）
    announcements = fetch_cninfo_announcements_last_n_months(code, months=months)
    fulltext_from_api = aggregate_by_category(announcements)

    # 2) 全文检索页摘要（可选，失败不影响主数据）
    summary = ""
    try:
        ft = fetch_fulltext_search_info(code)
        summary = (ft.get("summary") or "").strip()
        # 若 API 分类有内容，优先用 API 汇总覆盖 fulltext 片段
        for k in ["upcoming_trades", "market_info", "large_trades", "financial_status"]:
            if fulltext_from_api.get(k):
                continue
            fulltext_from_api[k] = fulltext_from_api.get(k) or (ft.get(k) or "")
    except Exception:
        pass

    if not summary and announcements:
        summary = f"去年11月19日至今日共{len(announcements)}条相关公告，已按交易/行情/大额交易/财务状况分类。"

    return {
        "summary": summary,
        "announcements": announcements,
        "fulltext": fulltext_from_api,
        "search_url": search_url,
    }


def _clean_text(text: str) -> str:
    """Normalize whitespace in a string."""
    return ' '.join(text.split())


def _extract_section(soup: BeautifulSoup, keywords: list) -> Dict[str, str]:
    """Extract sections whose heading contains any of the provided keywords.
    Returns a mapping from the matched heading (lower‑cased) to the cleaned text.
    """
    sections = {}
    for header in soup.find_all(['h3', 'h4']):
        heading = header.get_text(strip=True)
        low = heading.lower()
        if any(k in low for k in keywords):
            parts = []
            for sib in header.find_next_siblings():
                if sib.name in ['h3', 'h4']:
                    break
                parts.append(_clean_text(sib.get_text(separator=' ', strip=True)))
            sections[low] = '\n'.join(filter(None, parts))
    return sections


def fetch_fulltext_search_info(code: str) -> Dict:
    """Fetch CNInfo full‑text search page and parse key information.

    Args:
        code: Stock code (with or without sh/sz prefix).
    Returns:
        dict with keys:
            - summary: plain‑text summary of the whole page (first 300 chars).
            - upcoming_trades: text about upcoming trades/transactions.
            - market_info: market‑related info.
            - large_trades: large‑trade alerts.
            - financial_status: recent financial reports or status.
    """
    # Normalise to pure numeric code
    numeric = code
    if code.lower().startswith(('sh', 'sz')):
        numeric = code[2:]
    url = f"https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord={numeric}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    }
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    html = resp.text
    soup = BeautifulSoup(html, 'html.parser')

    # Entire page plain‑text (trimmed)
    full_text = _clean_text(soup.get_text(separator=' ', strip=True))
    summary = full_text[:300]

    # Define keyword groups
    keyword_map = {
        'upcoming_trades': ['交易', '买卖', '股份转让'],
        'market_info': ['行情', '价格', '走势'],
        'large_trades': ['大额', '大宗', '大笔'],
        'financial_status': ['财务', '报告', '披露', '年度报告', '季度报告']
    }
    sections_extracted = {}
    for key, kws in keyword_map.items():
        sec = _extract_section(soup, kws)
        # If multiple headings match, concatenate their texts
        if sec:
            sections_extracted[key] = '\n\n'.join(sec.values())
        else:
            sections_extracted[key] = ''

    return {
        'summary': summary,
        'upcoming_trades': sections_extracted.get('upcoming_trades', ''),
        'market_info': sections_extracted.get('market_info', ''),
        'large_trades': sections_extracted.get('large_trades', ''),
        'financial_status': sections_extracted.get('financial_status', ''),
    }
