# -*- coding: utf-8 -*-
"""
后端 API：接收股票代码，从新浪拉取实时与历史数据，分析后返回给前端。
"""
from fastapi import FastAPI, HTTPException, Query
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
from backend.app.services.news_service import fetch_stock_news

app = FastAPI(title="股票趋势分析 API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态前端：从项目根目录的 frontend 提供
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
    code: str = Query(..., description="股票代码，如 600519、000001、sh600519"),
):
    """
    根据股票代码从新浪获取实时行情、日 K 历史，并做趋势分析，一并返回给前端。
    """
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")

    normalized = normalize_stock_code(code)
    api = StockDataAPI()

    # 1) 实时行情
    realtime_list = get_realtime(api, code)
    realtime = realtime_list[0] if realtime_list else None
    if not realtime:
        raise HTTPException(status_code=404, detail=f"未获取到该股票实时数据: {code}")

    # 2) 日 K 历史（用于分析和图表）
    kline = get_kline(api, code, scale="day", datalen=120)
    print(f"[K线调试] get_kline 返回条数: {len(kline) if kline else 0}")

    df = None
    if kline:
        df = kline_to_dataframe(kline)
    if (not kline or df.empty) and normalized.startswith(("sh", "sz")):
        # 新浪无数据时尝试 akshare（需已安装 pip install akshare）
        try:
            from stock_trend.data_fetcher import get_stock_history
            df = get_stock_history(code, days=120)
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
    history = history_for_chart(df, limit=60)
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
async def get_cninfo(code: str = Query(..., description="股票代码，例如 600519")):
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

    """将新浪实时字段转为前端友好键名并保证可 JSON。"""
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
        "preClose": f("昨日收盘价"),
        "high": f("今日最高价"),
        "low": f("今日最低价"),
        "volume": r.get("成交的股票数"),
        "amount": r.get("成交金额"),
        "date": r.get("日期", ""),
        "time": r.get("时间", ""),
    }

@app.get("/api/stock/cninfo_extended")
async def get_cninfo_extended(
    code: str = Query(..., description="股票代码，例如 600519")
):
    code = code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="股票代码不能为空")
    normalized = normalize_stock_code(code)

    from backend.app.services.cninfo_service import (
        fetch_cninfo_summary_and_announcements,
    )
    from backend.app.services.cninfo_full_search_service import (
        fetch_fulltext_search_info,
    )

    try:
        cninfo_data = fetch_cninfo_summary_and_announcements(code)
        fulltext_data = fetch_fulltext_search_info(code)
    except Exception as e:
        raise HTTPException(
            status_code=502, detail=f"获取巨潮信息失败: {e}"
        )

    return {
        "code": normalized,
        "announcements_summary": cninfo_data.get("summary", ""),
        "announcements": cninfo_data.get("announcements", []),
        "fulltext": fulltext_data,   # 包含 summary、upcoming_trades、market_info、large_trades、financial_status
    }
