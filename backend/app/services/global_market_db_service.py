# -*- coding: utf-8 -*-
"""欧美行情按日持久化：MySQL 表存储，定时任务写入当日数据，近5日从本表读取。"""
import re
from datetime import datetime
from typing import Any, Dict, List

from backend.app.db import get_conn, ensure_database

# 名称若为时间格式（如 09:43:01）不写入
_TIME_NAME_PATTERN = re.compile(r"^\d{1,2}:\d{2}:\d{2}$")
CODE_TO_NAME: Dict[str, str] = {
    "b_UKX": "富时100指数",
    "b_DAX": "德国DAX指数",
    "b_CAC": "法国CAC40指数",
    "b_FTSEMIB": "富时意大利MIB指数",
    "gb_dji": "道琼斯",
    "gb_ixic": "纳斯达克",
    "gb_inx": "标普500指数",
}

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS global_market_daily (
    trade_date VARCHAR(20) NOT NULL,
    index_code VARCHAR(32) NOT NULL,
    index_name VARCHAR(128) NOT NULL,
    close_price DOUBLE NOT NULL,
    updated_at VARCHAR(32) NOT NULL,
    PRIMARY KEY (trade_date, index_code)
)
"""


def _get_conn():
    ensure_database()
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(_CREATE_SQL)
    conn.commit()
    return conn


def save_today(europe: List[Dict[str, Any]], us: List[Dict[str, Any]]) -> int:
    """
    将当日欧美行情写入数据库。同一 (trade_date, index_code) 已存在则更新。
    europe/us 每项需含 code, name, price（price 作为当日收盘价）。
    返回写入/更新的条数。
    """
    today = datetime.now().strftime("%Y-%m-%d")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows: List[tuple] = []
    for row in europe + us:
        code = (row.get("code") or "").strip()
        name = (row.get("name") or "").strip()
        if not code or _TIME_NAME_PATTERN.match(name):
            continue
        if not name:
            name = CODE_TO_NAME.get(code, code)
        price = row.get("price")
        if price is None:
            continue
        try:
            close = float(price)
        except (TypeError, ValueError):
            continue
        rows.append((today, code, name, close, now))
    if not rows:
        return 0
    conn = _get_conn()
    cur = conn.cursor()
    try:
        for (trade_date, index_code, index_name, close_price, updated_at) in rows:
            cur.execute(
                """INSERT INTO global_market_daily (trade_date, index_code, index_name, close_price, updated_at)
                   VALUES (%s, %s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE
                   index_name = VALUES(index_name),
                   close_price = VALUES(close_price),
                   updated_at = VALUES(updated_at)""",
                (trade_date, index_code, index_name, close_price, updated_at),
            )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def get_last_5_days() -> List[Dict[str, Any]]:
    """
    从数据库读取最近 5 个交易日收盘价，按日期倒序。
    返回: [ { "date": "2026-02-20", "closes": { "道琼斯": 49395, ... } }, ... ]
    """
    conn = _get_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            """SELECT DISTINCT trade_date FROM global_market_daily
               ORDER BY trade_date DESC LIMIT 5"""
        )
        dates = [row[0] for row in cur.fetchall()]
        if not dates:
            return []
        out: List[Dict[str, Any]] = []
        for d in dates:
            cur.execute(
                "SELECT index_name, close_price FROM global_market_daily WHERE trade_date = %s ORDER BY index_code",
                (d,),
            )
            closes = {row[0]: row[1] for row in cur.fetchall()}
            out.append({"date": d, "closes": closes})
        return out
    finally:
        conn.close()
