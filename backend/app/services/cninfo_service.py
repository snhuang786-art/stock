# -*- coding: utf-8 -*-
"""巨潮资讯公告爬取与解析服务"""
import re
from typing import List, Dict, Any
import requests
from bs4 import BeautifulSoup


def fetch_cninfo_summary_and_announcements(code: str) -> Dict[str, Any]:
    """
    根据股票代码获取巨潮资讯公告页面的摘要和结构化公告列表。
    
    Args:
        code: 股票代码（如 600519, sh600519, sz000001）
    
    Returns:
        {
            'summary': str,           # 纯文本摘要（前30行）
            'announcements': List[Dict]  # 公告列表 [{title, date, url}, ...]
        }
    """
    # 标准化代码：提取纯数字部分
    numeric = code
    if code.lower().startswith(('sh', 'sz')):
        numeric = code[2:]
    
    # 构造 orgId（左填充至7位）
    org_id = f"gssh{numeric.zfill(7)}"
    
    # 构造请求URL
    url = (
        f"https://www.cninfo.com.cn/new/disclosure/stock?"
        f"stockCode={numeric}&orgId={org_id}&sjstsBond=false"
    )
    
    # 下载页面
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    html = resp.text
    
    # 生成纯文本摘要（去除HTML标签）
    plain = re.sub(r'<[^>]+>', ' ', html)
    lines = [line.strip() for line in plain.splitlines() if line.strip()]
    summary = '\n'.join(lines[:30])
    
    # 解析公告列表
    announcements: List[Dict[str, str]] = []
    soup = BeautifulSoup(html, 'html.parser')
    
    # 查找公告表格
    table = soup.find('table', {'class': re.compile(r'table|announcement')})
    if table:
        rows = table.find_all('tr')
        for row in rows[1:]:  # 跳过表头
            cols = row.find_all('td')
            if len(cols) >= 2:
                # 提取日期
                date_text = cols[0].get_text(strip=True)
                # 提取标题和链接
                link_tag = cols[1].find('a')
                if link_tag:
                    title = link_tag.get_text(strip=True)
                    href = link_tag.get('href', '')
                    # 补全URL
                    if href and not href.startswith('http'):
                        href = f"https://www.cninfo.com.cn{href}"
                    announcements.append({
                        'title': title,
                        'date': date_text,
                        'url': href
                    })
                    if len(announcements) >= 10:
                        break
    
    return {
        'summary': summary,
        'announcements': announcements
    }
