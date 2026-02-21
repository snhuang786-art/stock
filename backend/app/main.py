# -*- coding: utf-8 -*-
"""
后端 API：接收股票代码，从新浪拉取实时与历史数据，分析后返回给前端。"""
from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
import sys
import requests

# 项目根 = stock_trend 目录，用于静态文件
_backend_dir = Path(__file__).resolve().parent  # backend/app
_root = _backend_dir.parent.parent  # backend -> stock_trend
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend.app.services.sina_service import (
    StockDataAPI,
    normalize_stock_code,
    get_realtime,
    get_kline,
    kline_to_dataframe,
)
from backend.app.services.analysis_service import analyze_to_dict, history_for_chart

from backend.app.services.watchlist_service import get_all as watchlist_get_all, add as watchlist_add, remove as watchlist_remove
from backend.app.services.news_service import fetch_stock_news

app = FastAPI(title="股票趋势分析 API", version="1.0.0")

# 定时任务：每 30 分钟拉取欧美行情并写入数据库（当日有则更新）
_scheduler = None


def _job_fetch_global_market():
    """拉取欧美行情并写入数据库（当日数据有则更新）。"""
    try:
        from backend.app.services.sina_global_market_service import (
            _fetch_quotes,
            EUROPE_LIST,
            US_LIST,
            _TIME_NAME_PATTERN,
        )
        from backend.app.services.global_market_db_service import save_today
        europe = _fetch_quotes(EUROPE_LIST)
        europe = [x for x in europe if not _TIME_NAME_PATTERN.match((x.get("name") or "").strip())]
        us = _fetch_quotes(US_LIST)
        save_today(europe, us)
    except Exception:
        pass


@app.on_event("startup")
def _start_scheduler():
    global _scheduler
    try:
        from backend.app.db import ensure_database
        ensure_database()
    except Exception:
        pass
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.interval import IntervalTrigger
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(_job_fetch_global_market, IntervalTrigger(minutes=30), id="global_market")
        _scheduler.start()
        _job_fetch_global_market()  # 启动时立即执行一次
    except Exception:
        _scheduler = None


@app.on_event("shutdown")
def _stop_scheduler():
    global _scheduler
    if _scheduler:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            pass
        _scheduler = None


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态前端：从项目根目录下 frontend 提供
_frontend = _root / "frontend"
if _frontend.exists():
    app.mount("/static", StaticFiles(directory=str(_frontend)), name="static")


@app.get("/")
async def index():
    """返回前端页面。"""
    index_file = _frontend / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "请将 frontend 目录置于项目根目录，并放置 index.html"}


@app.get("/api/stock/news")
async def get_stock_news(
    code: str = Query(..., description="股票代码"),
    name: str = Query("", description="股票名称，可选，用于新浪搜索"),
):
    """获取该股票相关重要新闻（新浪财经 + 巨潮资讯网），供前端文本框展示。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    api = StockDataAPI()
    realtime_list = get_realtime(api, code)
    stock_name = name.strip() or (realtime_list[0].get("股票名称", "") if realtime_list else "")
    news = fetch_stock_news(normalized, stock_name, max_per_source=12)
    return {"code": normalized, "name": stock_name, "news": news}


@app.get("/api/stock")
async def get_stock(
    code: str = Query(..., description="股票代码，如 600519、00001、sh600519"),
):
    """
    根据股票代码从新浪获取实时行情、日 K 历史，并做趋势分析，一并返回给前端。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")

    normalized = normalize_stock_code(code)
    api = StockDataAPI()

    # 1) 实时行情
    realtime_list = get_realtime(api, code)
    realtime = realtime_list[0] if realtime_list else None
    if not realtime:
        raise HTTPException(status_code=404, detail=f"未获取到该股票实时数据 {code}")

    # 2) 日 K 历史（180 天，前端显示全部）
    kline = get_kline(api, code, scale="day", datalen=180)
    print(f"[K线调试] get_kline 返回条数: {len(kline) if kline else 0}")

    df = None
    if kline:
        df = kline_to_dataframe(kline)
    if (not kline or df.empty) and normalized.startswith(("sh", "sz")):
        # 新浪无数据时尝试 akshare（需已安装 pip install akshare）
        try:
            from stock_trend.data_fetcher import get_stock_history
            df = get_stock_history(code, days=180)
            print(f"[K线调试] akshare 备用: shape={df.shape}")
        except Exception as e:
            print(f"[K线调试] akshare 备用失败: {e}")

    if df is None or df.empty:
        return {
            "code": normalized,
            "name": realtime.get("股票名称", ""),
            "realtime": _serialize_realtime(realtime),
            "history": [],
            "trend": None,
        }

    print(f"[K线调试] DataFrame: shape={df.shape}, columns={list(df.columns)}")
    trend = analyze_to_dict(df, window=30)
    history = history_for_chart(df, limit=180)
    print(f"[K线调试] 解析结果: history条数={len(history)}, trend={'有' if trend else '无'}")

    return {
        "code": normalized,
        "name": realtime.get("股票名称", ""),
        "realtime": _serialize_realtime(realtime),
        "history": history,
        "trend": trend,
    }


def _serialize_realtime(r: dict) -> dict:
    """将新浪实时字段转为前端友好键名并保证JSON兼容"""
    def f(key: str, default=None):
        v = r.get(key, default)
        if v is None or v == "":
            return default
        try:
            return float(v)
        except (TypeError, ValueError):
            return v

    return {
        "name": r.get("股票名称", ""),
        "current": f("当前价格"),
        "open": f("今日开盘价"),
        "preClose": f("昨日收盘"),
        "high": f("今日最高价"),
        "low": f("今日最低价"),
        "volume": r.get("成交的股票数"),
        "amount": r.get("成交金额"),
        "date": r.get("日期", ""),
        "time": r.get("时间", ""),
    }

# 新增接口：从巨潮资讯获取公告摘要和结构化列表
@app.get("/api/stock/cninfo")
async def get_cninfo(code: str = Query(..., description="股票代码，如 600519")):
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    from backend.app.services.cninfo_service import fetch_cninfo_summary_and_announcements
    try:
        data = fetch_cninfo_summary_and_announcements(code)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"获取巨潮信息失败: {e}")
    return {
        "code": normalized,
        "announcements_summary": data.get('summary', ''),
        "announcements": data.get('announcements', [])
    }


@app.get("/api/stock/cninfo_extended")
async def get_cninfo_extended(
    code: str = Query(..., description="股票代码，如 600519"),
    months: int = Query(3, description="汇总最近几个月，默认 3"),
):
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    search_url = f"https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord={normalized}"

    from backend.app.services.cninfo_full_search_service import fetch_cninfo_by_stock_code

    try:
        data = fetch_cninfo_by_stock_code(code, months=months)
    except Exception as e:
        return {
            "code": normalized,
            "announcements_summary": f"获取巨潮数据时发生错误（{e!s}），请点击下方链接在巨潮资讯网查看。",
            "announcements": [],
            "fulltext": {},
            "search_url": search_url,
            "financial_overview": None,
            "block_trades": [],
            "financial_statements": {},
            "announcements_saved": 0,
        }

    raw_announcements = data.get("announcements", [])
    from backend.app.services.cninfo_announcements_db_service import save_announcements
    announcements_saved = save_announcements(normalized, raw_announcements)

    announcements = [
        {"title": a.get("title"), "date": a.get("date"), "url": a.get("url")}
        for a in raw_announcements
    ]

    financial_overview = None
    try:
        api = StockDataAPI()
        realtime_list = get_realtime(api, code)
        realtime = realtime_list[0] if realtime_list else None
        if realtime:
            financial_overview = _serialize_realtime(realtime)
    except Exception:
        pass

    block_trades = []
    financial_statements = {}
    try:
        from backend.app.services.cninfo_finance_block_service import (
            fetch_block_trades,
            fetch_financial_summary,
        )
        block_trades = fetch_block_trades(normalized, limit=15)
        financial_statements = fetch_financial_summary(normalized)
    except Exception:
        pass

    return {
        "code": normalized,
        "announcements_summary": data.get("summary", ""),
        "announcements": announcements,
        "fulltext": data.get("fulltext", {}),
        "search_url": data.get("search_url", ""),
        "financial_overview": financial_overview,
        "block_trades": block_trades,
        "financial_statements": financial_statements,
        "announcements_saved": announcements_saved,
    }


@app.get("/api/stock/cninfo_announcements")
async def get_cninfo_announcements(
    code: str = Query(..., description="股票代码，如 600519"),
    limit: int = Query(100, ge=1, le=500, description="返回条数"),
):
    """查询已保存的该股票巨潮最新公告（数据库记录，按创建时间倒序）。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    from backend.app.services.cninfo_announcements_db_service import get_announcements
    rows = get_announcements(normalized, limit=limit)
    return {"code": normalized, "announcements": rows}


@app.get("/api/stock/ai_summary")
async def get_ai_summary(code: str = Query(..., description="股票代码，如 600519")):
    """汇总：实时行情、30日K线、最新公告、公司/行业资讯、主力罗盘、资金流入趋势、财务摘要，便于提交给 AI 分析。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    from backend.app.services.ai_summary_service import build_ai_summary
    return build_ai_summary(code)


@app.get("/api/stock/sina_info")
async def get_sina_info(code: str = Query(..., description="股票代码，如 600519")):
    """从新浪个股页获取：公司/行业资讯、资金流向链接、财务摘要。公司/行业资讯会写入数据库，新资讯追加记录。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    from backend.app.services.sina_stock_info_service import fetch_sina_stock_info
    from backend.app.services.sina_news_db_service import save_company_news
    data = fetch_sina_stock_info(normalized)
    # 将公司/行业资讯写入数据库（按股票区分，新资讯追加，文本格式存储）
    added = save_company_news(normalized, data.get("company_news") or [])
    return {"code": normalized, "company_news_saved": added, **data}


@app.get("/api/industry_fund_flow")
async def get_industry_fund_flow():
    """获取行业资金流今日/5日/10日排行前10（来源：东方财富 data.eastmoney.com/bkzj/hy）。"""
    from backend.app.services.eastmoney_industry_fund_flow_service import fetch_industry_fund_flow_top10
    try:
        data = fetch_industry_fund_flow_top10()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"获取行业资金流失败: {e}")
    return data


@app.get("/api/global_market")
async def get_global_market():
    """获取欧美当前行情（欧洲：欧元美元、英/德/法/意指数；美国：道琼斯、纳斯达克、标普等）。来源：新浪 hq.sinajs.cn"""
    from backend.app.services.sina_global_market_service import fetch_eu_us_market
    try:
        data = fetch_eu_us_market()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"获取欧美行情失败: {e}")
    return data


@app.get("/api/stock/sina_company_news")
async def get_sina_company_news(
    code: str = Query(..., description="股票代码，如 600519"),
    limit: int = Query(100, ge=1, le=500, description="返回条数"),
):
    """查询已保存的该股票新浪公司/行业资讯（数据库记录，按创建时间倒序）。"""
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)
    from backend.app.services.sina_news_db_service import get_company_news
    rows = get_company_news(normalized, limit=limit)
    return {"code": normalized, "company_news": rows}


# Watchlist endpoints
@app.get("/api/watchlist")
def get_watchlist():
    codes = watchlist_get_all()
    if not codes:
        return {"watchlist": []}
    normalized_list = [normalize_stock_code(c) for c in codes]
    api = StockDataAPI()
    try:
        realtime_list = api.get_sina_stock_realtime(normalized_list)
    except Exception:
        realtime_list = []
    # 按顺序组 [ { code, name }, ... ]，未取到名称则 name 为空
    result = []
    for i, code in enumerate(codes):
        name = ""
        if i < len(realtime_list) and realtime_list[i]:
            name = (realtime_list[i].get("股票名称") or "").strip()
        result.append({"code": code, "name": name})
    return {"watchlist": result}


@app.post("/api/watchlist")
def add_watchlist(item: dict = Body(...)):
    code = (item.get("code") or "").strip()
    if not code:
        raise HTTPException(status_code=400, detail="code required")
    normalized = normalize_stock_code(code)
    watchlist_add(normalized)
    return {"code": normalized}


@app.delete("/api/watchlist/{code}")
def remove_watchlist(code: str):
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="code required")
    normalized = normalize_stock_code(code)
    watchlist_remove(normalized)
    return {"code": normalized}
