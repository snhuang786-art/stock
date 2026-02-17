#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
AI工具包装器
用于在OpenClaw中调用AI搜索工具
"""

import subprocess
import json
import sys
import os

def run_ai_tool(command, keyword=""):
    """
    运行AI工具
    
    Args:
        command (str): 命令类型 (stocks/news/trend)
        keyword (str): 搜索关键词
    
    Returns:
        str: 工具输出结果
    """
    try:
        # 构建命令
        cmd = ["python", "ai_search_tool.py", command]
        if keyword:
            cmd.append(keyword)
        
        # 运行命令
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            timeout=30
        )
        
        if result.returncode == 0:
            return result.stdout
        else:
            return f"Error: {result.stderr}"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out"
    except Exception as e:
        return f"Error: {str(e)}"

def search_ai_stocks(keyword=""):
    """
    搜索AI股票信息
    """
    return run_ai_tool("stocks", keyword)

def search_ai_news(keyword=""):
    """
    搜索AI相关新闻
    """
    return run_ai_tool("news", keyword)

def get_ai_market_trend():
    """
    获取AI市场趋势
    """
    return run_ai_tool("trend")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python ai_tools_wrapper.py [stocks|news|trend] [keyword]")
        sys.exit(1)
    
    command = sys.argv[1]
    keyword = sys.argv[2] if len(sys.argv) > 2 else ""
    
    if command == "stocks":
        print(search_ai_stocks(keyword))
    elif command == "news":
        print(search_ai_news(keyword))
    elif command == "trend":
        print(get_ai_market_trend())
    else:
        print("Unknown command. Use 'stocks', 'news', or 'trend'")
        sys.exit(1)