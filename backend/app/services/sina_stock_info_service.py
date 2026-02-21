# -*- coding: utf-8 -*-
"""从新浪财经个股页 https://finance.sina.com.cn/realstock/company/sh600519/nc.shtml 解析公司/行业资讯、资金流向链接、财务摘要。"""
import re
from typing import List, Dict, Any, Optional
import requests
from bs4 import BeautifulSoup


def _sina_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://finance.sina.com.cn/",
    }


def _normalize_code(code: str) -> str:
    code = (code or "").strip()
    if code.lower().startswith(("sh", "sz")):
        return code
    if len(code) >= 6 and code.isdigit():
        return "sh" + code if code.startswith("6") else "sz" + code
    return "sh" + code[-6:] if len(code) >= 6 else "sh" + code


def _stock_url(code: str) -> str:
    normalized = _normalize_code(code)
    return f"https://finance.sina.com.cn/realstock/company/{normalized}/nc.shtml"


def _moneyflow_url(code: str) -> str:
    normalized = _normalize_code(code)
    return f"https://vip.stock.finance.sina.com.cn/moneyflow/#!ssfx!{normalized}"


def _vip_headers() -> dict:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Referer": "https://vip.stock.finance.sina.com.cn/moneyflow/",
    }


def _fetch_moneyflow_zjlrqs(code: str, num: int = 5) -> List[Dict[str, Any]]:
    """拉取新浪个股资金流入趋势接口，返回最近 num 日数据（含主力罗盘度、主力净流入等）。"""
    normalized = _normalize_code(code)
    url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/MoneyFlow.ssl_qsfx_zjlrqs"
    params = {"daima": normalized, "page": 1, "num": num, "sort": "opendate", "asc": 0}
    try:
        r = requests.get(url, params=params, headers=_vip_headers(), timeout=10)
        if r.status_code != 200:
            return []
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception:
        return []


def fetch_sina_stock_info(code: str) -> Dict[str, Any]:
    """
    从新浪个股页拉取：公司/行业资讯、资金流向链接、财务摘要。
    参考：https://finance.sina.com.cn/realstock/company/sh600519/nc.shtml
    """
    url = _stock_url(code)
    moneyflow_url = _moneyflow_url(code)
    # 资金流向详情页 https://vip.stock.finance.sina.com.cn/moneyflow/#!ssfx!sh600519 的四大模块说明
    _moneyflow_sections: List[Dict[str, str]] = [
        {"id": "ssfx", "title": "主力罗盘", "desc": "主力、散户资金买卖分布（金额与比例），散单/小单/大单/特大单分类净流入。"},
        {"id": "trend", "title": "资金走势对照", "desc": "资金走势与股价走势对照，观察资金与价格是否同步。"},
        {"id": "inflow", "title": "资金流入趋势", "desc": "资金净流入/流出趋势，多日净流入额与占比。"},
        {"id": "stage", "title": "阶段主力动向", "desc": "不同阶段（如 5 日/10 日）主力资金净流入与排名。"},
    ]
    for s in _moneyflow_sections:
        s["url"] = moneyflow_url

    result: Dict[str, Any] = {
        "page_url": url,
        "moneyflow_url": moneyflow_url,
        "moneyflow_sections": _moneyflow_sections,
        "company_news": [],
        "financial_summary": {},
        "fund_flow": [],  # 表格行：[ { "label": "金额(万元)", "main_buy", "main_sell", "retail_buy", "retail_sell" }, { "label": "比例", ... } ]
        "fund_flow_note": "",
        "fund_flow_compass": None,  # 主力罗盘：最新一日 { date, trade, changeratio_pct, turnover_pct, netamount_wan, ratioamount_pct, r0_net_wan, r0x_ratio, retail_net_wan }
        "fund_inflow_trend": [],  # 资金流入趋势：最近几日列表
    }
    try:
        # 拉取新浪资金流入趋势接口，得到主力罗盘与多日趋势
        zjlrqs = _fetch_moneyflow_zjlrqs(code, num=30)
        if zjlrqs:
            result["fund_inflow_trend"] = []
            for item in zjlrqs:
                try:
                    trade = float(item.get("trade", 0) or 0)
                    netamount = float(item.get("netamount", 0) or 0)
                    r0_net = float(item.get("r0_net", 0) or 0)
                    ratioamount = float(item.get("ratioamount", 0) or 0)
                    r0x_ratio = item.get("r0x_ratio")
                    if r0x_ratio is not None:
                        r0x_ratio = float(r0x_ratio)
                    changeratio = float(item.get("changeratio", 0) or 0)
                    turnover = float(item.get("turnover", 0) or 0)
                    # 换手率：接口多为 0.33 表示 0.33%，若值>1 则按已乘 100 处理为除以 100
                    turnover_pct = round(turnover / 100, 2) if turnover > 1 else round(turnover, 2)
                    result["fund_inflow_trend"].append({
                        "date": (item.get("opendate") or "").strip(),
                        "trade": round(trade, 2),
                        "changeratio_pct": round(changeratio * 100, 2),
                        "turnover_pct": turnover_pct,
                        "netamount_wan": round(netamount / 10000, 2),
                        "ratioamount_pct": round(ratioamount * 100, 2),
                        "r0_net_wan": round(r0_net / 10000, 2),
                        "r0x_ratio": round(r0x_ratio, 2) if r0x_ratio is not None else None,
                        "retail_net_wan": round((netamount - r0_net) / 10000, 2),
                    })
                except (TypeError, ValueError):
                    continue
            if result["fund_inflow_trend"]:
                result["fund_flow_compass"] = result["fund_inflow_trend"][0]
    except Exception:
        pass

    try:
        r = requests.get(url, headers=_sina_headers(), timeout=12)
        if r.status_code != 200:
            return result
        # 优先使用页面声明的 charset（新浪个股页多为 gb2312）
        enc = r.apparent_encoding or "utf-8"
        meta = re.search(rb'<meta[^>]+charset\s*=\s*["\']?([^"\'>\s]+)', r.content[:4000], re.I)
        if meta:
            enc = meta.group(1).decode("ascii", errors="ignore").strip()
            if enc.lower() == "gb2312":
                enc = "gbk"
        try:
            html = r.content.decode(enc, errors="replace")
        except Exception:
            html = r.content.decode("utf-8", errors="replace")
        soup = BeautifulSoup(html, "html.parser")

        # 1) 公司资讯：找「公司资讯」标题后的 ul（可能在兄弟节点），再取 li > a
        company_news: List[Dict[str, str]] = []
        for h in soup.find_all(["h2", "h3", "h4"]):
            if "公司资讯" not in (h.get_text() or ""):
                continue
            # ul 可能在 parent 内，也可能在后续兄弟节点
            ul = h.find_next("ul")
            if not ul:
                parent = h.find_parent()
                if parent:
                    for u in parent.find_all("ul", limit=3):
                        ul = u
                        break
            if ul:
                for li in ul.find_all("li", limit=15):
                    a = li.find("a", href=True)
                    if not a:
                        continue
                    title = (a.get_text() or "").strip()
                    href = a.get("href", "")
                    if not title or len(title) < 4:
                        continue
                    if href and not href.startswith("http"):
                        href = "https://finance.sina.com.cn" + href if href.startswith("/") else url
                    span = li.find("span")
                    date_str = ""
                    if span:
                        date_match = re.match(r"\((\d{2}-\d{2})\)", (span.get_text() or "").strip())
                        if date_match:
                            date_str = date_match.group(1)
                    if not date_str:
                        date_match = re.match(r"\((\d{2}-\d{2})\)", (li.get_text() or "").strip())
                        date_str = date_match.group(1) if date_match else ""
                    company_news.append({"date": date_str, "title": title[:120], "url": href or url})
            if company_news:
                break
        # 备用：正则从 HTML 中提取公司资讯链接（应对结构差异，如 <span>(02-15)</span><a href="...">标题</a>）
        if not company_news and "公司资讯" in html:
            for m in re.finditer(
                r'<span>\((\d{2}-\d{2})\)</span>\s*<a\s+href=["\']([^"\']+)["\'][^>]*>([^<]+)</a>',
                html,
                re.I,
            ):
                href = m.group(2).strip()
                title = (m.group(3) or "").strip()
                if len(title) < 4:
                    continue
                if not href.startswith("http"):
                    href = "https://finance.sina.com.cn" + href if href.startswith("/") else url
                company_news.append({"date": m.group(1), "title": title[:120], "url": href})
                if len(company_news) >= 12:
                    break
            if not company_news:
                for m in re.finditer(
                    r"\((\d{2}-\d{2})\)\s*<a\s+href=[\"']([^\"']+)[\"'][^>]*>([^<]+)</a>",
                    html,
                    re.I,
                ):
                    href = m.group(2).strip()
                    title = (m.group(3) or "").strip()
                    if len(title) < 4:
                        continue
                    if not href.startswith("http"):
                        href = "https://finance.sina.com.cn" + href if href.startswith("/") else url
                    company_news.append({"date": m.group(1), "title": title[:120], "url": href})
                    if len(company_news) >= 12:
                        break
        result["company_news"] = company_news[:12]

        # 2) 财务摘要：找「财务摘要」后的表格。报告期可能在表前一行或表内第一行；若无则从表前 HTML 正则提取
        financial: Dict[str, Any] = {}
        for h in soup.find_all(["h2", "h3", "h4"]):
            if "财务摘要" not in (h.get_text() or ""):
                continue
            table = h.find_next("table")
            if not table:
                continue
            rows = table.find_all("tr")
            if not rows:
                continue
            periods: List[str] = []
            header_cells = rows[0].find_all(["th", "td"])
            for c in header_cells:
                t = (c.get_text() or "").strip()
                if t and re.match(r"\d{4}-\d{2}", t):
                    periods.append(t)
            if not periods:
                # 新浪页：报告期常在表前一行（单独 tr 或 div），表内第一行是指标名+数值
                chunk = html
                idx_h = html.find("财务摘要")
                if idx_h >= 0:
                    idx_t = html.find("<table", idx_h)
                    if idx_t > idx_h:
                        chunk = html[idx_h:idx_t]
                # 按出现顺序去重
                for m in re.finditer(r"\d{4}-\d{2}", chunk):
                    p = m.group(0)
                    if p not in periods:
                        periods.append(p)
                periods = periods[:8]
            if not periods:
                # 表内第一行是指标名+数值时，用列数推断周期数，周期占位为列1..n
                ncols = len(header_cells)
                if ncols >= 2:
                    periods = [f"期{i+1}" for i in range(ncols - 1)]
            financial["periods"] = periods
            financial["items"] = []
            # 若第一行已是指标名+数值（无报告期表头），则从第一行开始取
            start_row = 0 if (periods and periods[0].startswith("期")) or not any(
                re.match(r"\d{4}-\d{2}", (c.get_text() or "").strip()) for c in header_cells
            ) else 1
            for tr in rows[start_row:]:
                cells = tr.find_all(["td", "th"])
                if len(cells) < 2:
                    continue
                name = (cells[0].get_text() or "").strip()
                if not name or re.match(r"\d{4}-\d{2}", name):
                    continue
                n = len(periods) if periods else min(len(cells) - 1, 5)
                values = [(c.get_text() or "").strip() for c in cells[1 : 1 + n]]
                financial["items"].append({"name": name, "values": values})
            if financial["items"]:
                result["financial_summary"] = financial
            break

        # 3) 资金流向：按表格整理。新浪页占位符 @mainIn@/@mainOut@ 等，若已替换为数字则解析
        fund_flow_rows: List[Dict[str, str]] = []
        for h in soup.find_all(["h2", "h3", "h4"]):
            if "资金流向" not in (h.get_text() or ""):
                continue
            table = h.find_next("table")
            while table:
                rows = table.find_all("tr")
                header_row_idx = -1
                for i, tr in enumerate(rows):
                    cells = tr.find_all(["th", "td"])
                    cell_texts = [ (c.get_text() or "").strip() for c in cells ]
                    joined = "".join(cell_texts)
                    if "主力买入" in joined or "主力卖出" in joined:
                        header_row_idx = i
                        break
                if header_row_idx >= 0 and header_row_idx + 1 < len(rows):
                    def _cell(v: str) -> str:
                        if not v or re.match(r"@\w+@", v):
                            return "—"
                        return v.strip()
                    for tr in rows[header_row_idx + 1 :]:
                        cells = tr.find_all(["td", "th"])
                        if len(cells) >= 5:
                            label = (cells[0].get_text() or "").strip()
                            vals = [ (c.get_text() or "").strip() for c in cells[1:5] ]
                            if label and not re.match(r"@\w+@", label):
                                fund_flow_rows.append({
                                    "label": label,
                                    "main_buy": _cell(vals[0]) if len(vals) > 0 else "—",
                                    "main_sell": _cell(vals[1]) if len(vals) > 1 else "—",
                                    "retail_buy": _cell(vals[2]) if len(vals) > 2 else "—",
                                    "retail_sell": _cell(vals[3]) if len(vals) > 3 else "—",
                                })
                    if fund_flow_rows:
                        break
                table = table.find_next("table")
            if fund_flow_rows:
                break
        if not fund_flow_rows:
            # 默认表格结构，占位符或无法解析时展示「—」与链接
            result["fund_flow_note"] = "主力/散户资金流向数据由页面动态加载，请点击下方链接在新浪财经查看。"
        result["fund_flow"] = fund_flow_rows if fund_flow_rows else [
            {"label": "金额(万元)", "main_buy": "—", "main_sell": "—", "retail_buy": "—", "retail_sell": "—"},
            {"label": "比例", "main_buy": "—", "main_sell": "—", "retail_buy": "—", "retail_sell": "—"},
        ]

    except Exception:
        result["fund_flow"] = [
            {"label": "金额(万元)", "main_buy": "—", "main_sell": "—", "retail_buy": "—", "retail_sell": "—"},
            {"label": "比例", "main_buy": "—", "main_sell": "—", "retail_buy": "—", "retail_sell": "—"},
        ]
        result["fund_flow_note"] = "主力/散户资金流向数据请点击下方链接在新浪财经查看。"
    return result
