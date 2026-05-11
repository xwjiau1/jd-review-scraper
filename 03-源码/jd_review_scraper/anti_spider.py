"""Anti-spider strategies: UA rotation, delay, retry, rate-limit handling, and optional cookie injection."""

import logging
import random
import time
from typing import Any, Dict, List, Optional

import requests

from .constants import (
    DEFAULT_CONFIG,
    JD_ITEM_REFERER,
    USER_AGENT_POOL,
)

logger = logging.getLogger(__name__)


class AntiSpider:
    """Encapsulates anti-detection request logic for JD comment API.

    Features:
      - Random User-Agent selection per request.
      - Enforced minimum interval between requests (1–3 s).
      - Exponential-backoff retry (up to 3 attempts).
      - Automatic slowdown on HTTP 429/403 (sleep 5–10 s then retry).
      - Shared ``requests.Session`` for connection reuse and cookie persistence.
      - Optional cookie-string injection (e.g. from a logged-in browser).
    """

    def __init__(
        self,
        session: Optional[requests.Session] = None,
        config: Optional[dict] = None,
        cookies: Optional[str] = None,
    ) -> None:
        self.session = session or requests.Session()
        self.config = config or DEFAULT_CONFIG.copy()
        self._last_request_time: float = 0.0
        self._raw_cookie_str: Optional[str] = cookies
        if cookies:
            self._inject_cookies(cookies)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def request(self, url: str) -> requests.Response:
        """Execute a GET request with full anti-spider protection.

        Args:
            url: Target URL.

        Returns:
            Successful ``requests.Response``.

        Raises:
            requests.exceptions.RequestException: When all retries are exhausted.
        """
        max_retries = self.config.get("max_retries", 3)
        backoff_base = self.config.get("backoff_base", 2.0)

        for attempt in range(max_retries):
            self._wait_if_needed()
            headers = self._build_headers()

            try:
                response = self.session.get(
                    url,
                    headers=headers,
                    timeout=self.config.get("timeout", 15),
                )
            except requests.exceptions.RequestException as exc:
                logger.warning("Request failed (attempt %d/%d): %s", attempt + 1, max_retries, exc)
                if attempt == max_retries - 1:
                    raise
                sleep_time = backoff_base ** attempt
                logger.info("Backing off for %.1f s before retry …", sleep_time)
                time.sleep(sleep_time)
                continue

            # Rate-limit / block detection
            if response.status_code in (403, 429):
                logger.warning("HTTP %d detected — slowing down …", response.status_code)
                if attempt < max_retries - 1:
                    slowdown = random.uniform(
                        self.config.get("rate_limit_interval_min", 5.0),
                        self.config.get("rate_limit_interval_max", 10.0),
                    )
                    time.sleep(slowdown)
                    continue
                # Last attempt also failed with 403/429 — raise
                response.raise_for_status()

            # Handle "系统繁忙" body (JD's soft-block)
            if "系统繁忙" in response.text or "system busy" in response.text.lower():
                logger.warning("JD '系统繁忙' soft-block detected (attempt %d/%d).", attempt + 1, max_retries)
                if attempt < max_retries - 1:
                    slowdown = random.uniform(5.0, 15.0)
                    logger.info("Backing off for %.1f s before retry …", slowdown)
                    time.sleep(slowdown)
                    # Rotate UA for next attempt
                    continue
                # Last attempt — let caller see the response
                return response

            # Success or other 4xx/5xx
            try:
                response.raise_for_status()
            except requests.exceptions.HTTPError:
                if attempt == max_retries - 1:
                    raise
                sleep_time = backoff_base ** attempt
                logger.info("HTTP error — backing off for %.1f s …", sleep_time)
                time.sleep(sleep_time)
                continue

            self._last_request_time = time.time()
            return response

        # Should never reach here, but satisfies type checker
        raise requests.exceptions.RequestException("All retries exhausted.")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_headers(self) -> dict:
        """Return request headers with a random UA and proper Referer."""
        return {
            "User-Agent": random.choice(USER_AGENT_POOL),
            "Referer": JD_ITEM_REFERER,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

    def _wait_if_needed(self) -> None:
        """Ensure minimum interval between consecutive requests."""
        elapsed = time.time() - self._last_request_time
        min_interval = random.uniform(
            self.config.get("min_interval", 1.0),
            self.config.get("max_interval", 3.0),
        )
        if elapsed < min_interval:
            sleep_for = min_interval - elapsed
            logger.debug("Delaying %.2f s to respect crawl interval …", sleep_for)
            time.sleep(sleep_for)

    def _inject_cookies(self, cookie_str: str) -> None:
        """Parse a raw cookie string and inject into the session jar."""
        for part in cookie_str.split(";"):
            part = part.strip()
            if "=" not in part:
                continue
            name, _, value = part.partition("=")
            name = name.strip()
            value = value.strip()
            if name:
                self.session.cookies.set(name, value, domain=".jd.com")
        logger.info("Injected cookies into requests session: %d entries.", len(self.session.cookies))
