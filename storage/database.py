#!/usr/bin/env python3
"""
storage/database.py - SQLite 数据库层
严格按方案 DDL 实现 3 张表：products / comments / crawl_logs
"""
import sqlite3
import os
from datetime import datetime
from typing import List, Optional, Dict, Any

DB_FILE = os.environ.get("JD_CRAWLER_DB", "jd_reviews.db")

DDL = """
-- 商品信息表（维度表）
CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id      TEXT NOT NULL UNIQUE,
    product_name    TEXT,
    product_url     TEXT,
    category        TEXT,
    brand           TEXT,
    first_crawl_at  TIMESTAMP,
    last_crawl_at   TIMESTAMP,
    total_comments  INTEGER DEFAULT 0,
    status          INTEGER DEFAULT 1
);

-- 评论数据表（事实表）
CREATE TABLE IF NOT EXISTS comments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    comment_id      TEXT NOT NULL UNIQUE,
    product_id      TEXT NOT NULL,
    user_id         TEXT,
    user_nickname   TEXT,
    user_level      TEXT,
    score           INTEGER,
    is_bad          INTEGER DEFAULT 0,
    bad_reason      TEXT,
    content         TEXT NOT NULL,
    content_length  INTEGER,
    has_image       INTEGER DEFAULT 0,
    image_count     INTEGER DEFAULT 0,
    has_video       INTEGER DEFAULT 0,
    useful_vote     INTEGER DEFAULT 0,
    reply_count     INTEGER DEFAULT 0,
    product_color   TEXT,
    product_size    TEXT,
    comment_time    TIMESTAMP NOT NULL,
    comment_date    DATE,
    comment_year    INTEGER,
    comment_month   INTEGER,
    comment_week    INTEGER,
    crawl_time      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    crawl_batch     TEXT,
    source_api      TEXT DEFAULT 'productPageComments',
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE INDEX IF NOT EXISTS idx_comments_product_id ON comments(product_id);
CREATE INDEX IF NOT EXISTS idx_comments_comment_time ON comments(comment_time);
CREATE INDEX IF NOT EXISTS idx_comments_comment_date ON comments(comment_date);
CREATE INDEX IF NOT EXISTS idx_comments_is_bad ON comments(is_bad);
CREATE INDEX IF NOT EXISTS idx_comments_score ON comments(score);
CREATE INDEX IF NOT EXISTS idx_comments_crawl_batch ON comments(crawl_batch);

-- 抓取任务日志表
CREATE TABLE IF NOT EXISTS crawl_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id        TEXT NOT NULL,
    product_id      TEXT NOT NULL,
    start_time      TIMESTAMP,
    end_time        TIMESTAMP,
    status          TEXT,
    pages_total     INTEGER,
    pages_done      INTEGER,
    comments_count  INTEGER,
    error_msg       TEXT,
    UNIQUE(batch_id, product_id)
);
"""


def init_db(db_path: str = DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(DDL)
    conn.commit()
    return conn


def get_conn(db_path: str = DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


# ---------- products ----------
def upsert_product(
    conn: sqlite3.Connection,
    product_id: str,
    product_name: Optional[str] = None,
    product_url: Optional[str] = None,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    total_comments: Optional[int] = None,
) -> None:
    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT INTO products(product_id, product_name, product_url, category, brand, first_crawl_at, last_crawl_at, total_comments)
        VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE(?, 0))
        ON CONFLICT(product_id) DO UPDATE SET
            product_name=COALESCE(excluded.product_name, product_name),
            product_url=COALESCE(excluded.product_url, product_url),
            category=COALESCE(excluded.category, category),
            brand=COALESCE(excluded.brand, brand),
            last_crawl_at=excluded.last_crawl_at,
            total_comments=COALESCE(excluded.total_comments, total_comments)
        """,
        (product_id, product_name, product_url, category, brand, now, now, total_comments),
    )
    conn.commit()


def get_product(conn: sqlite3.Connection, product_id: str) -> Optional[Dict[str, Any]]:
    row = conn.execute("SELECT * FROM products WHERE product_id=?", (product_id,)).fetchone()
    return dict(row) if row else None


def update_product_total(conn: sqlite3.Connection, product_id: str) -> None:
    conn.execute(
        "UPDATE products SET total_comments=(SELECT COUNT(*) FROM comments WHERE product_id=?) WHERE product_id=?",
        (product_id, product_id),
    )
    conn.commit()


# ---------- comments ----------
def insert_comments(
    conn: sqlite3.Connection,
    rows: List[Dict[str, Any]],
    on_conflict: str = "ignore",
) -> int:
    if not rows:
        return 0
    sql = f"""
        INSERT OR {on_conflict.upper()} INTO comments(
            comment_id, product_id, user_id, user_nickname, user_level, score,
            is_bad, bad_reason, content, content_length, has_image, image_count,
            has_video, useful_vote, reply_count, product_color, product_size,
            comment_time, comment_date, comment_year, comment_month, comment_week,
            crawl_batch, source_api
        ) VALUES (
            :comment_id, :product_id, :user_id, :user_nickname, :user_level, :score,
            :is_bad, :bad_reason, :content, :content_length, :has_image, :image_count,
            :has_video, :useful_vote, :reply_count, :product_color, :product_size,
            :comment_time, :comment_date, :comment_year, :comment_month, :comment_week,
            :crawl_batch, :source_api
        )
    """
    cur = conn.executemany(sql, rows)
    conn.commit()
    return cur.rowcount


def count_comments(conn: sqlite3.Connection, product_id: str) -> int:
    row = conn.execute("SELECT COUNT(*) FROM comments WHERE product_id=?", (product_id,)).fetchone()
    return row[0] if row else 0


def get_comments_by_date(
    conn: sqlite3.Connection,
    product_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    is_bad: Optional[int] = None,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    sql = "SELECT * FROM comments WHERE 1=1"
    params = []
    if product_id:
        sql += " AND product_id=?"
        params.append(product_id)
    if start_date:
        sql += " AND comment_date>=?"
        params.append(start_date)
    if end_date:
        sql += " AND comment_date<=?"
        params.append(end_date)
    if is_bad is not None:
        sql += " AND is_bad=?"
        params.append(is_bad)
    sql += " ORDER BY comment_time DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


# ---------- crawl_logs ----------
def create_log(
    conn: sqlite3.Connection,
    batch_id: str,
    product_id: str,
) -> int:
    now = datetime.now().isoformat()
    cur = conn.execute(
        """
        INSERT INTO crawl_logs(batch_id, product_id, status, start_time, pages_done, comments_count)
        VALUES (?, ?, 'running', ?, 0, 0)
        ON CONFLICT(batch_id, product_id) DO UPDATE SET
            status='running', start_time=excluded.start_time,
            end_time=NULL, error_msg=NULL, pages_done=0, comments_count=0
        RETURNING id
        """,
        (batch_id, product_id, now),
    )
    row = cur.fetchone()
    conn.commit()
    return row[0] if row else 0


def update_log_progress(
    conn: sqlite3.Connection,
    batch_id: str,
    product_id: str,
    pages_done: int,
    comments_count: int,
) -> None:
    conn.execute(
        "UPDATE crawl_logs SET pages_done=?, comments_count=? WHERE batch_id=? AND product_id=?",
        (pages_done, comments_count, batch_id, product_id),
    )
    conn.commit()


def finish_log(
    conn: sqlite3.Connection,
    batch_id: str,
    product_id: str,
    status: str = "done",
    error_msg: Optional[str] = None,
    pages_total: Optional[int] = None,
) -> None:
    now = datetime.now().isoformat()
    conn.execute(
        """
        UPDATE crawl_logs
        SET status=?, end_time=?, error_msg=?, pages_total=COALESCE(?, pages_total)
        WHERE batch_id=? AND product_id=?
        """,
        (status, now, error_msg, pages_total, batch_id, product_id),
    )
    conn.commit()


def get_log(conn: sqlite3.Connection, batch_id: str, product_id: str) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM crawl_logs WHERE batch_id=? AND product_id=?",
        (batch_id, product_id),
    ).fetchone()
    return dict(row) if row else None


def list_logs(conn: sqlite3.Connection, batch_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if batch_id:
        rows = conn.execute(
            "SELECT * FROM crawl_logs WHERE batch_id=? ORDER BY id", (batch_id,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM crawl_logs ORDER BY id DESC LIMIT 200").fetchall()
    return [dict(r) for r in rows]
