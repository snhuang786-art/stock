# -*- coding: utf-8 -*-
"""Utility to fetch and parse detailed stock information from CNInfo fulltext search.

The function `fetch_fulltext_search_info` takes a stock code (e.g., 601012, sh601012, sz000001)
and returns a dictionary with a plain‑text summary and extracted sections such as upcoming
trades, market info, large‑trade alerts and recent financial status.

Because the exact HTML of CNInfo may change, the implementation uses generic heuristics:
- Locate heading tags (h3/h4) that contain keywords.
- Collect all sibling elements until the next heading.
- Clean the extracted text.
"""
import re
from typing import Dict
import requests
from bs4 import BeautifulSoup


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
