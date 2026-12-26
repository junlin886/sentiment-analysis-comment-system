# -*- coding: utf-8 -*-
"""SQLite 数据访问层：建库、建表、通用查询、密码哈希。"""
import os
import sqlite3
import hashlib
import datetime
import config


def now():
    """统一时间格式，便于按日期分组统计。"""
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def hash_password(username, password):
    """pbkdf2 加盐哈希，只用标准库。"""
    salt = ('srs:' + username).encode('utf-8')
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000).hex()


def verify_password(username, password, stored):
    return hash_password(username, password) == stored


def get_conn():
    os.makedirs(os.path.dirname(config.DATABASE), exist_ok=True)
    conn = sqlite3.connect(config.DATABASE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db():
    """建库建表，写入默认管理员与基础情感词典。可重复执行。"""
    conn = get_conn()
    try:
        with open(config.SCHEMA_FILE, 'r', encoding='utf-8') as f:
            conn.executescript(f.read())

        # 默认管理员
        cur = conn.execute('SELECT id FROM users WHERE username = ?', (config.DEFAULT_ADMIN,))
        if cur.fetchone() is None:
            conn.execute(
                'INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)',
                (config.DEFAULT_ADMIN,
                 hash_password(config.DEFAULT_ADMIN, config.DEFAULT_PASSWORD),
                 'admin', now())
            )

        # 后台自定义词典示例（内置词典见 analyzer.py）
        seeds = [('性价比高', 1, 1.6), ('踩雷', -1, 1.8), ('回购', 1, 1.4), ('翻车', -1, 1.6)]
        for word, polarity, weight in seeds:
            conn.execute(
                'INSERT OR IGNORE INTO sentiment_lexicon (word, polarity, weight, source) VALUES (?, ?, ?, ?)',
                (word, polarity, weight, '系统预置')
            )
        conn.commit()
    finally:
        conn.close()


def query(sql, params=()):
    """返回 list[dict]，结果集为空返回 []。"""
    conn = get_conn()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """执行写操作，返回 lastrowid。"""
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def executescript(sql):
    conn = get_conn()
    try:
        conn.executescript(sql)
        conn.commit()
    finally:
        conn.close()
