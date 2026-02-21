# -*- coding: utf-8 -*-
"""MySQL 连接配置，供 watchlist、资讯、公告、欧美行情等模块共用。"""
import pymysql

MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "abc123",
    "database": "stock",
    "charset": "utf8mb4",
}


def get_conn():
    """返回 MySQL 连接。使用前需确保数据库 stock 已存在（首次可执行 CREATE DATABASE IF NOT EXISTS stock）。"""
    return pymysql.connect(**MYSQL_CONFIG)


def ensure_database():
    """确保数据库 stock 存在；无 database 连接一次并创建。"""
    cfg = {k: v for k, v in MYSQL_CONFIG.items() if k != "database"}
    conn = pymysql.connect(**cfg)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE DATABASE IF NOT EXISTS stock CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
    finally:
        conn.close()
