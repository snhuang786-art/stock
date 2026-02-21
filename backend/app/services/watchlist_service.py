# -*- coding: utf-8 -*-
"""MySQL 自选股服务。

提供：
- get_all() -> List[str]：返回所有已保存的股票代码（已归一化）。
- add(code: str) -> None：若不存在则插入。
- remove(code: str) -> None：删除指定代码。
"""
from typing import List

from backend.app.db import get_conn, ensure_database

_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS watchlist (
    code VARCHAR(32) PRIMARY KEY
)
"""


def _get_conn():
    ensure_database()
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(_TABLE_SQL)
    conn.commit()
    return conn


def get_all() -> List[str]:
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT code FROM watchlist ORDER BY code")
            rows = cur.fetchall()
        return [row[0] for row in rows]
    finally:
        conn.close()


def add(code: str) -> None:
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT IGNORE INTO watchlist (code) VALUES (%s)", (code,))
        conn.commit()
    finally:
        conn.close()


def remove(code: str) -> None:
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM watchlist WHERE code = %s", (code,))
        conn.commit()
    finally:
        conn.close()
