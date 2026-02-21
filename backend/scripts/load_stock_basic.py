# -*- coding: utf-8 -*-
"""将 backend/stock_basic.json 导入 MySQL stock_basic 表。从项目根目录执行: python -m backend.scripts.load_stock_basic"""
import sys
from pathlib import Path

# 项目根 = 含 backend 的目录
_root = Path(__file__).resolve().parent.parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend.app.db import ensure_database
from backend.app.services.stock_basic_db_service import load_from_json

def main():
    ensure_database()
    # backend/stock_basic.json
    json_path = Path(__file__).resolve().parent.parent / "stock_basic.json"
    n = load_from_json(str(json_path))
    print(f"已导入 {n} 条 A 股基础数据到表 stock_basic。")

if __name__ == "__main__":
    main()
