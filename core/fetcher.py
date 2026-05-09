#!/usr/bin/env python3
"""
core/fetcher.py - HTTP 请求层 + 反爬策略
"""
import random
import time
import logging
from typing import Optional, Dict, Any
import requests

from core.config import (
    COMMENT_API, DEFAULT_PAGE_SIZE, SORT_TYPE_TIME_DESC,
    BACKOFF_BASE, BACKOFF_JITTER, BACKOFF_MAX_RETRIES,
    SLEEP_PAGE_MIN, SLEEP_PAGE_MAX, SLEEP_PRODUCT_MIN, SLEEP_PRODUCT_MAX,
)

logger = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

REFERERS = [
    "https://item.jd.com/",
    "https://search.jd.com/",
    "https://www.jd.com/",
]


class Fetcher:
    def __init__(self, cookies: Optional[str] = None, proxy: Optional[str] = None):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        })
        if cookies:
            for part in cookies.split(";"):
                if "=" in part:
                    k, v = part.strip().split("=", 1)
                    self.session.cookies.set(k, v)
        self.proxy = {"http": proxy, "https": proxy} if proxy else None

    def _random_ua(self) -> str:
        return random.choice(USER_AGENTS)

    def _random_referer(self, product_id: str) -> str:
        base = random.choice(REFERERS)
        if "item.jd.com" in base:
            return f"{base}{product_id}.html"
        return base

    def _backoff(self, attempt: int) -> None:
        sleep_sec = BACKOFF_BASE * (2 ** attempt) + random.randint(0, BACKOFF_JITTER)
        logger.warning(f"HTTP 异常触发退避，等待 {sleep_sec} 秒…")
        time.sleep(sleep_sec)

    def fetch_page(
        self,
        product_id: str,
        page: int = 0,
        score: int = 0,
        sort_type: int = SORT_TYPE_TIME_DESC,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> Optional[Dict[str, Any]]:
        params = {
            "productId": product_id,
            "score": score,
            "sortType": sort_type,
            "page": page,
            "pageSize": page_size,
            "isShadowSku": 0,
            "fold": 1,
        }
        headers = {
            "User-Agent": self._random_ua(),
            "Referer": self._random_referer(product_id),
        }

        for attempt in range(BACKOFF_MAX_RETRIES):
            try:
                resp = self.session.get(
                    COMMENT_API,
                    params=params,
                    headers=headers,
                    proxies=self.proxy,
                    timeout=(10, 30),
                )
                if resp.status_code in (403, 429):
                    logger.warning(f"收到 {resp.status_code}，product={product_id} page={page}")
                    self._backoff(attempt)
                    continue
                resp.raise_for_status()
                try:
                    data = resp.json()
                except requests.exceptions.JSONDecodeError as je:
                    logger.warning(f"JSON 解析失败（可能被封或返回 HTML）: {je}")
                    return None
                return data
            except requests.exceptions.Timeout:
                logger.warning(f"请求超时 (attempt {attempt + 1}/{BACKOFF_MAX_RETRIES})")
                self._backoff(attempt)
            except requests.exceptions.HTTPError as e:
                logger.warning(f"HTTP 错误 {e} (attempt {attempt + 1}/{BACKOFF_MAX_RETRIES})")
                if resp.status_code >= 500:
                    self._backoff(attempt)
                else:
                    break
            except Exception as e:
                logger.error(f"请求异常: {e}")
                break
        return None

    def sleep_between_pages(self) -> None:
        t = random.uniform(SLEEP_PAGE_MIN, SLEEP_PAGE_MAX)
        logger.debug(f"页间休眠 {t:.2f}s")
        time.sleep(t)

    def sleep_between_products(self) -> None:
        t = random.uniform(SLEEP_PRODUCT_MIN, SLEEP_PRODUCT_MAX)
        logger.info(f"商品间休眠 {t:.2f}s")
        time.sleep(t)
