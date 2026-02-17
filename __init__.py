"""
股票趋势量化分析包。

主要模块：
- data_fetcher: 从 akshare 获取 A 股历史数据
- analysis: 计算技术指标并估计趋势
- plotting: 可视化行情和指标
"""

__all__ = ["get_stock_history", "analyze_trend"]


def __getattr__(name):
    """延迟导入，避免加载 stock_trend 时强制加载 data_fetcher（akshare）。"""
    if name == "get_stock_history":
        from .data_fetcher import get_stock_history
        return get_stock_history
    if name == "analyze_trend":
        from .analysis import analyze_trend
        return analyze_trend
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

