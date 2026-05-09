#!/usr/bin/env python3
"""
core/pipeline.py - 完整流程编排
串行抓取，带 batch_id 与断点续传。
sortType=6 时间倒序；遇到 comment_time < start_date 立即终止翻页。
"""
import logging
from datetime import datetime, date
from typing import List, Optional

from core.fetcher import Fetcher
from core.parser import parse_page
from core.classifier import classify
from core.config import SORT_TYPE_TIME_DESC, DEFAULT_PAGE_SIZE, MAX_PAGES
from utils.batch import generate_batch_id
from utils.time_parser import parse_time

from storage.database import (
    init_db, get_conn, upsert_product, update_product_total,
    insert_comments, create_log, update_log_progress, finish_log, get_log,
)

logger = logging.getLogger(__name__)


def crawl_product(
    fetcher: Fetcher,
    product_id: str,
    start_date: Optional[date],
    end_date: Optional[date],
    batch_id: str,
    resume: bool = True,
    max_pages: Optional[int] = None,
) -> dict:
    conn = get_conn()
    log = get_log(conn, batch_id, product_id) if resume else None

    start_page = 0
    if log and log.get("status") == "running":
        start_page = log.get("pages_done", 0)
        logger.info(f"断点续传: {product_id} 从第 {start_page} 页开始")
    else:
        create_log(conn, batch_id, product_id)

    pages_done = start_page
    comments_count = log["comments_count"] if log else 0
    should_stop = False
    error_msg = None

    page = start_page
    while True:
        if max_pages is not None and page >= max_pages:
            logger.info(f"达到最大页数限制 {max_pages}，停止")
            break

        logger.info(f"[{product_id}] 抓取第 {page} 页…")
        data = fetcher.fetch_page(
            product_id, page=page,
            sort_type=SORT_TYPE_TIME_DESC, page_size=DEFAULT_PAGE_SIZE,
        )
        if data is None:
            error_msg = f"第 {page} 页请求失败"
            logger.error(error_msg)
            break

        comments = parse_page(data)
        if not comments:
            logger.info(f"[{product_id}] 第 {page} 页无评论，结束")
            break

        to_insert = []
        for c in comments:
            ct_str = c["comment_time"]
            try:
                ct = datetime.fromisoformat(ct_str)
            except Exception:
                ct = datetime.now()

            # 日期范围过滤（核心逻辑：时间倒序，遇到早于 start_date 立即终止）
            if start_date and ct.date() < start_date:
                logger.info(f"[{product_id}] 遇到早于 {start_date} 的评论，终止该商品")
                should_stop = True
                break
            if end_date and ct.date() > end_date:
                continue

            score = c.get("score", 5)
            classification = classify(score, c.get("content", ""))
            c["is_bad"] = classification["is_bad"]
            c["bad_reason"] = classification["bad_reason"]
            c["product_id"] = product_id
            c["crawl_batch"] = batch_id
            c["source_api"] = "productPageComments"
            to_insert.append(c)

        if to_insert:
            inserted = insert_comments(conn, to_insert, on_conflict="ignore")
            comments_count += inserted
            logger.info(f"[{product_id}] 第 {page} 页入库 {inserted} 条")

        pages_done = page + 1
        update_log_progress(conn, batch_id, product_id, pages_done, comments_count)
        update_product_total(conn, product_id)
        upsert_product(conn, product_id)

        if should_stop:
            break

        fetcher.sleep_between_pages()
        page += 1

    status = "done" if not error_msg else "failed"
    finish_log(conn, batch_id, product_id, status=status, error_msg=error_msg, pages_total=pages_done)
    conn.close()

    return {
        "product_id": product_id,
        "pages_done": pages_done,
        "comments_count": comments_count,
        "status": status,
        "error_msg": error_msg,
    }


def run_pipeline(
    product_ids: List[str],
    start_date_str: Optional[str] = None,
    end_date_str: Optional[str] = None,
    cookies: Optional[str] = None,
    proxy: Optional[str] = None,
    max_pages: Optional[int] = None,
    resume: bool = True,
) -> List[dict]:
    init_db()
    fetcher = Fetcher(cookies=cookies, proxy=proxy)
    batch_id = generate_batch_id()
    logger.info(f"===== 批次 {batch_id} 开始 =====")

    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else None
    end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date() if end_date_str else None

    results = []
    for idx, pid in enumerate(product_ids, 1):
        logger.info(f"[{idx}/{len(product_ids)}] 开始抓取商品 {pid}")
        res = crawl_product(
            fetcher, pid, start_date, end_date, batch_id,
            resume=resume, max_pages=max_pages,
        )
        results.append(res)
        if idx < len(product_ids):
            fetcher.sleep_between_products()

    logger.info(f"===== 批次 {batch_id} 结束 =====")
    return results
