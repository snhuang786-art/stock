# -*- coding: utf-8 -*-
"""巨潮公告-最新公告持久化：MySQL 表存储，按股票区分，新公告追加记录，文本格式保存。"""
import pymysql
from datetime import datetime
from typing import List, Dict, Any

from backend.app.db import get_conn, ensure_database

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS cninfo_announcements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    stock_code VARCHAR(32) NOT NULL,
    announcement_date VARCHAR(32),
    title TEXT NOT NULL,
    url VARCHAR(500) NOT NULL,
    category VARCHAR(128),
    text_line TEXT,
    created_at VARCHAR(32) NOT NULL,
    UNIQUE KEY uk_stock_url (stock_code, url(255))
)
"""


def _get_conn():
    ensure_database()
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute(_CREATE_SQL)
    conn.commit()
    return conn


def _to_text_line(item: Dict[str, Any]) -> str:
    """将单条公告转为一行文本：日期\t标题\t分类\t链接"""
    date = (item.get("date") or item.get("announcement_date") or "").strip()
    title = (item.get("title") or "").strip()
    category = (item.get("category") or "").strip()
    url = (item.get("url") or "").strip()
    if category:
        return f"{date}\t{title}\t{category}\t{url}"
    return f"{date}\t{title}\t{url}"


def save_announcements(stock_code: str, announcements: List[Dict[str, Any]]) -> int:
    """
    将巨潮最新公告写入数据库。同一股票下按 url 去重，仅新增不存在的记录。
    每条记录保存为文本格式 text_line：日期\\t标题\\t分类\\t链接（无分类则为 日期\\t标题\\t链接）。
    返回本次新增条数。
    """
    if not stock_code or not announcements:
        return 0
    stock_code = stock_code.strip()
    conn = _get_conn()
    cur = conn.cursor()
    added = 0
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    try:
        for item in announcements:
            url = (item.get("url") or "").strip()
            title = (item.get("title") or "").strip()
            if not url or not title:
                continue
            ann_date = (item.get("date") or item.get("announcement_date") or "").strip()
            category = (item.get("category") or "").strip()
            text_line = _to_text_line(item)
            try:
                cur.execute(
                    "INSERT INTO cninfo_announcements (stock_code, announcement_date, title, url, category, text_line, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (stock_code, ann_date, title, url, category or None, text_line, now),
                )
                added += 1
            except pymysql.IntegrityError:
                pass
        conn.commit()
    finally:
        conn.close()
    return added


def get_announcements(stock_code: str, limit: int = 100) -> List[Dict[str, Any]]:
    """
    按股票代码查询已保存的巨潮公告，按 id 倒序。
    返回列表，每项含 id, stock_code, announcement_date, title, url, category, text_line, created_at。
    """
    if not stock_code:
        return []
    stock_code = stock_code.strip()
    conn = _get_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, stock_code, announcement_date, title, url, category, text_line, created_at FROM cninfo_announcements WHERE stock_code = %s ORDER BY id DESC LIMIT %s",
            (stock_code, limit),
        )
        rows = cur.fetchall()
        return [
            {
                "id": r[0],
                "stock_code": r[1],
                "announcement_date": r[2],
                "title": r[3],
                "url": r[4],
                "category": r[5],
                "text_line": r[6],
                "created_at": r[7],
            }
            for r in rows
        ]
    finally:
        conn.close()
