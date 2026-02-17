# -*- coding: utf-8 -*-
"""从新浪财经、巨潮资讯网获取股票相关新闻与公告。"""
import re
import urllib.parse
from typing import List, Dict, Any

import requests


def _sina_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://finance.sina.com.cn/",
    }


def _cninfo_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Referer": "http://www.cninfo.com.cn/",
        "Origin": "http://www.cninfo.com.cn",
    }


def fetch_sina_stock_news(keyword: str, max_items: int = 15) -> List[Dict[str, Any]]:
    """
    从新浪财经搜索与股票/行业相关的新闻。
    keyword: 股票名称或代码，用于搜索。
    返回 [{ title, url, source, date }]
    """
    out: List[Dict[str, Any]] = []
    try:
        # 新浪财经股票频道滚动接口（返回 JSON）
        roll_url = "https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2509&k=&num=25"
        r = requests.get(roll_url, headers=_sina_headers(), timeout=10)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict) and data.get("result", {}).get("data"):
                for item in data["result"]["data"]:
                    if len(out) >= max_items:
                        break
                    title = (item.get("title") or "").strip()
                    url = (item.get("url") or item.get("id") or "").strip()
                    if not title or not url:
                        continue
                    if "sina" not in url and not url.startswith("http"):
                        url = "https://finance.sina.com.cn" + url if url.startswith("/") else "https://finance.sina.com.cn/stock/" + url
                    out.append({
                        "title": title,
                        "url": url,
                        "source": "新浪财经",
                        "date": (item.get("ctime") or item.get("date") or ""),
                    })
    except Exception as e:
        pass  # 忽略单源失败

    if not out and keyword:
        try:
            # 按关键词搜索新浪新闻
            q = urllib.parse.quote(keyword)
            search_url = f"https://search.sina.com.cn/?q={q}&range=all&c=news&num=20"
            r = requests.get(search_url, headers=_sina_headers(), timeout=10)
            r.encoding = "utf-8"
            if r.status_code == 200:
                html = r.text
                # 简单提取链接与标题（新浪搜索结果结构）
                for m in re.finditer(
                    r'<a[^>]+href="(https?://[^"]+)"[^>]*>([^<]+)</a>',
                    html,
                    re.I,
                ):
                    url, title = m.group(1), (m.group(2) or "").strip()
                    if "sina.com.cn" in url and len(title) > 4 and "新闻" in html[m.start():m.start() + 200]:
                        out.append({
                            "title": title[:120],
                            "url": url,
                            "source": "新浪财经",
                            "date": "",
                        })
                        if len(out) >= max_items:
                            break
        except Exception:
            pass

    return out[:max_items]


def fetch_cninfo_announcements(stock_code: str, max_items: int = 15) -> List[Dict[str, Any]]:
    """
    从巨潮资讯网获取该股票相关公告。
    stock_code: 6 位代码或 sh/sz 前缀格式。
    返回 [{ title, url, source, date }]
    """
    out: List[Dict[str, Any]] = []
    code = stock_code.strip().lower()
    if code.startswith(("sh", "sz")):
        pure_code = code[2:]
        column = "sse" if code.startswith("sh") else "szse"
        plate = "sh" if code.startswith("sh") else "sz"
    else:
        pure_code = code[-6:] if len(code) >= 6 else code
        if pure_code.startswith("6"):
            column, plate = "sse", "sh"
        elif pure_code.startswith(("0", "3")):
            column, plate = "szse", "sz"
        else:
            return out

    try:
        url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
        payload = {
            "pageNum": 1,
            "pageSize": max_items,
            "column": column,
            "tabName": "fulltext",
            "plate": plate,
            "searchkey": pure_code,
            "secid": "",
            "category": "category_ndbg_szsh;category_bndbg_szsh;category_rcjy_szsh",
            "trade": "",
            "seccode": pure_code,
        }
        r = requests.post(url, headers=_cninfo_headers(), data=payload, timeout=12)
        if r.status_code != 200:
            return out
        data = r.json()
        if not isinstance(data, dict):
            return out
        announcements = data.get("announcements") or []
        for a in announcements:
            if len(out) >= max_items:
                break
            title = (a.get("announcementTitle") or a.get("title") or "").strip()
            adj = (a.get("adjunctUrl") or "").strip()
            if not title:
                continue
            # 巨潮公告 PDF 链接
            if adj and not adj.startswith("http"):
                adj = "http://static.cninfo.com.cn/" + adj
            announcement_id = a.get("announcementId") or ""
            if not adj and announcement_id:
                adj = f"http://www.cninfo.com.cn/new/disclosure/detail?announcementId={announcement_id}"
            out.append({
                "title": title,
                "url": adj or "http://www.cninfo.com.cn",
                "source": "巨潮资讯网",
                "date": (a.get("announcementTime") or a.get("secCode") or "")[:10],
            })
    except Exception as e:
        pass

    return out[:max_items]


def fetch_stock_news(stock_code: str, stock_name: str, max_per_source: int = 12) -> List[Dict[str, Any]]:
    """
    汇总新浪财经与巨潮资讯网的相关新闻/公告，去重后按来源分组返回。
    返回 [{ title, url, source, date }, ...]
    """
    keyword = stock_name or stock_code
    sina_list = fetch_sina_stock_news(keyword, max_items=max_per_source)
    cninfo_list = fetch_cninfo_announcements(stock_code, max_items=max_per_source)

    seen = set()
    result: List[Dict[str, Any]] = []
    for item in sina_list + cninfo_list:
        key = (item.get("title") or "").strip()[:80]
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result
