# -*- coding: utf-8 -*-
"""汇总实时行情、K线、公告、资讯、主力罗盘、资金流入趋势、财务摘要，生成便于提交给 AI 分析的文本。"""
from typing import Dict, Any, List, Optional

from backend.app.services.sina_service import (
    StockDataAPI,
    normalize_stock_code,
    get_realtime,
    get_kline,
    kline_to_dataframe,
)
from backend.app.services.analysis_service import history_for_chart


def build_ai_summary(code: str) -> Dict[str, Any]:
    """
    汇总：实时行情、K线（180天）、最新公告（DB）、公司/行业资讯（DB）、主力罗盘、资金流入趋势、财务摘要。
    返回 { code, summary_text, sections }，summary_text 为完整文本便于复制给 AI。
    """
    code = (code or "").strip()
    if not code:
        return {"code": "", "summary_text": "", "sections": {}}
    normalized = normalize_stock_code(code)
    sections: Dict[str, str] = {}
    parts: List[str] = []
    api = StockDataAPI()

    # 1) 实时行情
    try:
        realtime_list = get_realtime(api, code)
        realtime = realtime_list[0] if realtime_list else None
        if realtime:
            name = realtime.get("股票名称", "")
            cur = realtime.get("当前价格", "")
            open_ = realtime.get("今日开盘价", "")
            pre = realtime.get("昨日收盘", "")
            high = realtime.get("今日最高价", "")
            low = realtime.get("今日最低价", "")
            vol = realtime.get("成交的股票数", "")
            amt = realtime.get("成交金额", "")
            dt = realtime.get("日期", "")
            tm = realtime.get("时间", "")
            lines = [
                f"股票：{name}（{normalized}）",
                f"当前价：{cur}  今开：{open_}  昨收：{pre}  最高：{high}  最低：{low}",
                f"成交量：{vol}  成交额：{amt}  更新时间：{dt} {tm}",
            ]
            text = "\n".join(lines)
            sections["realtime"] = text
            parts.append("## 实时行情\n" + text)
    except Exception:
        sections["realtime"] = "获取失败"
        parts.append("## 实时行情\n获取失败")

    # 2) K线数据（180 天，与前端日 K 线一致，显示全部）
    try:
        kline = get_kline(api, code, scale="day", datalen=180)
        df = kline_to_dataframe(kline) if kline else None
        if df is not None and not df.empty:
            history = history_for_chart(df, limit=180)
            lines = ["日期\t开盘\t最高\t最低\t收盘\t成交量"]
            for h in (history or []):
                d = h.get("date") or h.get("day", "")
                o = h.get("open", "")
                hi = h.get("high", "")
                lo = h.get("low", "")
                c = h.get("close", "")
                v = h.get("volume", "")
                lines.append(f"{d}\t{o}\t{hi}\t{lo}\t{c}\t{v}")
            text = "\n".join(lines)
            sections["kline"] = text
            parts.append("## K线数据\n" + text)
        else:
            sections["kline"] = "无数据"
            parts.append("## K线数据\n无数据")
    except Exception:
        sections["kline"] = "获取失败"
        parts.append("## K线数据\n获取失败")

    # 3) 最新公告（数据库）
    try:
        from backend.app.services.cninfo_announcements_db_service import get_announcements
        rows = get_announcements(normalized, limit=50)
        if rows:
            lines = []
            for r in rows:
                text_line = r.get("text_line") or ""
                if text_line:
                    lines.append(text_line)
                else:
                    lines.append(f"{r.get('announcement_date', '')}\t{r.get('title', '')}\t{r.get('url', '')}")
            text = "\n".join(lines)
            sections["announcements"] = text
            parts.append("## 最新公告（巨潮）\n" + text)
        else:
            sections["announcements"] = "暂无已保存公告"
            parts.append("## 最新公告（巨潮）\n暂无已保存公告，请先在股票分析页查询该股以拉取并保存。")
    except Exception:
        sections["announcements"] = "获取失败"
        parts.append("## 最新公告（巨潮）\n获取失败")

    # 4) 公司/行业资讯（数据库）
    try:
        from backend.app.services.sina_news_db_service import get_company_news
        rows = get_company_news(normalized, limit=30)
        if rows:
            lines = [r.get("text_line", "").strip() or f"{r.get('news_date', '')}\t{r.get('title', '')}\t{r.get('url', '')}" for r in rows if r.get("title")]
            text = "\n".join(lines)
            sections["company_news"] = text
            parts.append("## 公司/行业资讯（新浪）\n" + text)
        else:
            sections["company_news"] = "暂无已保存资讯"
            parts.append("## 公司/行业资讯（新浪）\n暂无已保存资讯，请先在股票分析页查询该股以拉取并保存。")
    except Exception:
        sections["company_news"] = "获取失败"
        parts.append("## 公司/行业资讯（新浪）\n获取失败")

    # 5) 主力罗盘 + 资金流入趋势 + 财务摘要（拉取新浪信息）
    try:
        from backend.app.services.sina_stock_info_service import fetch_sina_stock_info
        sina = fetch_sina_stock_info(normalized)
        compass = sina.get("fund_flow_compass")
        trend = sina.get("fund_inflow_trend", [])
        financial = sina.get("financial_summary", {})

        if compass:
            lines = [
                f"日期：{compass.get('date', '')}  最新价：{compass.get('trade', '')}  涨跌幅：{compass.get('changeratio_pct', '')}%",
                f"换手率：{compass.get('turnover_pct', '')}%  净流入(万)：{compass.get('netamount_wan', '')}  净流入率：{compass.get('ratioamount_pct', '')}%",
                f"主力净流入(万)：{compass.get('r0_net_wan', '')}  主力罗盘度：{compass.get('r0x_ratio', '')}°  散户净流入(万)：{compass.get('retail_net_wan', '')}",
            ]
            text = "\n".join(lines)
            sections["fund_compass"] = text
            parts.append("## 主力罗盘\n" + text)
        else:
            sections["fund_compass"] = "无数据"
            parts.append("## 主力罗盘\n无数据")

        if trend:
            lines = ["日期\t收盘价\t涨跌幅%\t换手率%\t净流入(万)\t净流入率%\t主力净流入(万)\t主力罗盘度\t散户净流入(万)"]
            for t in trend[:30]:
                lines.append(
                    f"{t.get('date', '')}\t{t.get('trade', '')}\t{t.get('changeratio_pct', '')}\t{t.get('turnover_pct', '')}\t{t.get('netamount_wan', '')}\t{t.get('ratioamount_pct', '')}\t{t.get('r0_net_wan', '')}\t{t.get('r0x_ratio', '')}\t{t.get('retail_net_wan', '')}"
                )
            text = "\n".join(lines)
            sections["fund_inflow_trend"] = text
            parts.append("## 资金流入趋势（近30日）\n" + text)
        else:
            sections["fund_inflow_trend"] = "无数据"
            parts.append("## 资金流入趋势\n无数据")

        if financial.get("periods") and financial.get("items"):
            lines = ["指标\t" + "\t".join(financial["periods"])]
            for item in financial.get("items", []):
                vals = item.get("values", [])
                lines.append((item.get("name", "") or "").strip() + "\t" + "\t".join(str(v) for v in vals))
            text = "\n".join(lines)
            sections["financial_summary"] = text
            parts.append("## 财务摘要（新浪）\n" + text)
        else:
            sections["financial_summary"] = "无数据"
            parts.append("## 财务摘要（新浪）\n无数据")
    except Exception:
        sections["fund_compass"] = "获取失败"
        sections["fund_inflow_trend"] = "获取失败"
        sections["financial_summary"] = "获取失败"
        parts.append("## 主力罗盘\n获取失败")
        parts.append("## 资金流入趋势\n获取失败")
        parts.append("## 财务摘要\n获取失败")

    # 6) 行业资金流（今日/5日/10日排行前10，东方财富）
    try:
        from backend.app.services.eastmoney_industry_fund_flow_service import fetch_industry_fund_flow_top10

        def _fmt_inflow(v: Any) -> str:
            if v is None:
                return "—"
            try:
                n = float(v)
                if n >= 1e8:
                    return f"{n / 1e8:.2f}亿"
                if n >= 1e4:
                    return f"{n / 1e4:.2f}万"
                return str(int(n))
            except (TypeError, ValueError):
                return str(v)

        data = fetch_industry_fund_flow_top10()
        lines = ["来源：东方财富 行业板块资金流"]

        for title, key in [("今日排行前10", "today_top10"), ("5日排行前10", "5day_top10"), ("10日排行前10", "10day_top10")]:
            rows = data.get(key) or []
            lines.append(f"\n【{title}】")
            if not rows:
                lines.append("无数据")
                continue
            lines.append("排名\t行业\t净流入")
            for r in rows:
                name = r.get("name") or "—"
                inflow = _fmt_inflow(r.get("net_inflow"))
                lines.append(f"{r.get('rank', '')}\t{name}\t{inflow}")

        text = "\n".join(lines)
        sections["industry_fund_flow"] = text
        parts.append("## 行业资金流（东方财富）\n" + text)
    except Exception:
        sections["industry_fund_flow"] = "获取失败"
        parts.append("## 行业资金流（东方财富）\n获取失败")

    # 7) 欧美行情（当前行情 + 近5日收盘价，来源：新浪 + 数据库）
    try:
        from backend.app.services.sina_global_market_service import fetch_eu_us_market
        data = fetch_eu_us_market()
        europe = data.get("europe") or []
        us = data.get("us") or []
        last_5_days = data.get("last_5_days") or []
        lines = ["来源：新浪财经 hq.sinajs.cn，近5日来自数据库"]
        lines.append("\n【欧洲】")
        for row in europe:
            name = (row.get("name") or row.get("code") or "").strip()
            price = row.get("price")
            change = row.get("change")
            pct = row.get("change_pct")
            if not name:
                continue
            p_str = str(price) if price is not None else "—"
            c_str = (f"{change:+.2f}" if change is not None else "—")
            pc_str = (f"{pct:+.2f}%" if pct is not None else "—")
            lines.append(f"{name}\t最新 {p_str}\t涨跌 {c_str}\t涨跌幅 {pc_str}")
        lines.append("\n【美国】")
        for row in us:
            name = (row.get("name") or row.get("code") or "").strip()
            price = row.get("price")
            change = row.get("change")
            pct = row.get("change_pct")
            if not name:
                continue
            p_str = str(price) if price is not None else "—"
            c_str = (f"{change:+.2f}" if change is not None else "—")
            pc_str = (f"{pct:+.2f}%" if pct is not None else "—")
            lines.append(f"{name}\t最新 {p_str}\t涨跌 {c_str}\t涨跌幅 {pc_str}")
        if last_5_days:
            lines.append("\n【近5日收盘价（按日期）】")
            for item in last_5_days:
                d = item.get("date") or ""
                closes = item.get("closes") or {}
                if not d:
                    continue
                lines.append(f"\n{d}")
                for name, close in sorted(closes.items()):
                    lines.append(f"  {name}\t{close}")
        text = "\n".join(lines)
        sections["global_market"] = text
        parts.append("## 欧美行情（新浪 + 数据库近5日）\n" + text)
    except Exception:
        sections["global_market"] = "获取失败"
        parts.append("## 欧美行情\n获取失败")

    body = "\n\n".join(parts)
    header = "你是股票量化分析的专家，请根据给出的信息分析，并给出近期的预测。\n\n以下为数据汇总："
    summary_text = header + "\n\n" + body
    return {
        "code": normalized,
        "summary_text": summary_text,
        "sections": sections,
    }
