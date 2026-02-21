# -*- coding: utf-8 -*-
"""中国 A 股股票基础信息表：从 stock_basic.json 导入并持久化到 MySQL。"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.db import get_conn, ensure_database

_TABLE_NAME = "stock_basic"

# 与 JSON data.fields 顺序一致
FIELDS = [
    "ts_code",
    "symbol",
    "name",
    "area",
    "industry",
    "cnspell",
    "market",
    "list_date",
    "act_name",
    "act_ent_type",
    "fullname",
    "exchange",
    "list_status",
    "curr_type",
    "enname",
    "delist_date",
    "is_hs",
]

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS stock_basic (
    ts_code VARCHAR(32) NOT NULL PRIMARY KEY,
    symbol VARCHAR(16) NOT NULL,
    name VARCHAR(128) NOT NULL,
    area VARCHAR(64),
    industry VARCHAR(128),
    cnspell VARCHAR(64),
    market VARCHAR(32),
    list_date VARCHAR(16),
    act_name VARCHAR(128),
    act_ent_type VARCHAR(128),
    fullname VARCHAR(256),
    exchange VARCHAR(16),
    list_status VARCHAR(8),
    curr_type VARCHAR(8),
    enname VARCHAR(256),
    delist_date VARCHAR(16),
    is_hs VARCHAR(8),
    INDEX idx_symbol (symbol),
    INDEX idx_name (name(32)),
    INDEX idx_industry (industry(32))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def _get_conn():
    ensure_database()
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(_CREATE_SQL)
    conn.commit()
    return conn


def _row_to_value(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def load_from_json(filepath: str) -> int:
    """
    从 stock_basic.json（含 request_id/code/data.fields + data.items）读取并写入/更新表。
    返回写入或更新的行数。
    """
    path = Path(filepath)
    if not path.is_file():
        return 0
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    payload = data.get("data") or {}
    fields = payload.get("fields") or []
    items = payload.get("items") or []
    if not items:
        return 0
    # 按 FIELDS 顺序从每条 item 按 JSON 的 fields 下标取值
    field_pos = [fields.index(f) if f in fields else -1 for f in FIELDS]
    ordered = [
        [_row_to_value(item[pos]) if 0 <= pos < len(item) else None for pos in field_pos]
        for item in items
    ]

    if not ordered:
        return 0

    conn = _get_conn()
    cur = conn.cursor()
    placeholders = ", ".join(["%s"] * len(FIELDS))
    cols = ", ".join(FIELDS)
    # 使用 REPLACE 或 ON DUPLICATE KEY UPDATE 以便重复执行时更新
    update_set = ", ".join([f"{f} = VALUES({f})" for f in FIELDS if f != "ts_code"])
    sql = f"""INSERT INTO {_TABLE_NAME} ({cols}) VALUES ({placeholders})
              ON DUPLICATE KEY UPDATE {update_set}"""
    try:
        cur.executemany(sql, ordered)
        conn.commit()
        return len(ordered)
    finally:
        conn.close()


def get_by_ts_code(ts_code: str) -> Optional[Dict[str, Any]]:
    """按 ts_code 查询一条记录。"""
    if not ts_code or not ts_code.strip():
        return None
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(FIELDS)} FROM {_TABLE_NAME} WHERE ts_code = %s",
                (ts_code.strip(),),
            )
            row = cur.fetchone()
        if not row:
            return None
        return dict(zip(FIELDS, row))
    finally:
        conn.close()


def get_by_symbol(symbol: str) -> Optional[Dict[str, Any]]:
    """按 symbol 查询一条记录（若有多个取第一个）。"""
    if not symbol or not symbol.strip():
        return None
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(FIELDS)} FROM {_TABLE_NAME} WHERE symbol = %s LIMIT 1",
                (symbol.strip(),),
            )
            row = cur.fetchone()
        if not row:
            return None
        return dict(zip(FIELDS, row))
    finally:
        conn.close()


def get_all(limit: int = 10000) -> List[Dict[str, Any]]:
    """返回全部股票列表（可限制条数），按 ts_code 排序。"""
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(FIELDS)} FROM {_TABLE_NAME} ORDER BY ts_code LIMIT %s",
                (limit,),
            )
            rows = cur.fetchall()
        return [dict(zip(FIELDS, r)) for r in rows]
    finally:
        conn.close()
