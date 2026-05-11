"""Playwright-based browser automation scraper for JD product reviews.

This module uses a real browser (Chromium) to open JD product pages,
inject user-provided cookies to bypass login/anti-spider checks,
scroll to the comment section, and extract review data from the DOM
or by intercepting network requests.

Usage::

    from jd_review_scraper.playwright_scraper import PlaywrightScraper

    scraper = PlaywrightScraper()
    reviews = scraper.scrape(
        product_id="100008054085",
        cookies="...",  # copied from browser
        max_reviews=500,
        date_range=("2026-01-01", "2026-05-08"),
        score_ratio={"good": 0.7, "bad": 0.3},
    )
"""

import logging
import os
import random
import re
import shutil
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from playwright.sync_api import sync_playwright, Page, Locator

from .parser import parse_comments

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
JD_PC_ITEM_URL = "https://item.jd.com/{product_id}.html"
JD_H5_ITEM_URL = "https://item.m.jd.com/product/{product_id}.html"
JD_COMMENT_API_PATTERN = re.compile(r"productPageComments\.action")

# DOM selectors — these may drift if JD changes their frontend.
# We keep a small list of fallbacks.
COMMENT_TAB_SELECTORS = [
    '#detail .tab-con li:has-text("商品评价")',
    '#detail .tab-main li:has-text("商品评价")',
    '#detail .tab-con li[data-anchor="#comment"]',
    '.detail .ETab .tab-con li:has-text("评价")',
    'li:has-text("商品评价")',
]

COMMENT_LIST_SELECTOR = ".comment-list .comment-item, .J-comment-item, .comment-item"
COMMENT_ITEM_SELECTORS = [
    ".comment-list .comment-item",
    ".J-comment-item",
    ".comment-item",
    "[data-sku] .comment-item",
]

NEXT_PAGE_SELECTORS = [
    ".ui-pager-next",
    ".next",
    ".ui-pager-next:not(.disabled)",
    'a[aria-label="Next"]',
]

# Star-score mapping for JD DOM (1–5)
STAR_CLASS_PATTERNS = [
    ("star5", 5),
    ("star4", 4),
    ("star3", 3),
    ("star2", 2),
    ("star1", 1),
]


# ---------------------------------------------------------------------------
# PlaywrightScraper
# ---------------------------------------------------------------------------

class PlaywrightScraper:
    """Browser-automation review scraper using Playwright.

    Requires Playwright and Chromium to be installed::

        pip install playwright
        playwright install chromium

    On systems where ``playwright install`` fails due to network issues,
    the scraper will automatically fall back to a system-installed Chrome
    or Chromium binary if one is found in ``PATH``.
    """

    def __init__(
        self,
        headless: bool = True,
        viewport: Optional[Dict[str, int]] = None,
        slow_mo: int = 500,
    ) -> None:
        self.headless = headless
        self.viewport = viewport or {"width": 1920, "height": 1080}
        self.slow_mo = slow_mo  # ms between Playwright actions

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def scrape(
        self,
        product_id: str,
        cookies: Optional[str] = None,
        max_reviews: int = 500,
        date_range: Optional[Tuple[str, str]] = None,
        score_ratio: Optional[Dict[str, float]] = None,
        use_h5: bool = False,
        timeout: int = 30000,
    ) -> List[Dict[str, Any]]:
        """Scrape reviews for a single product via browser automation.

        Args:
            product_id: JD product SKU.
            cookies: Cookie string copied from a logged-in browser
                     (e.g. ``"pt_key=xxx; pt_pin=xxx; ..."``).
                     **Strongly recommended** — without cookies JD will
                     redirect to login on most cloud-server IPs.
            max_reviews: Hard cap on total reviews to collect (default 500).
            date_range: Optional ``(start_date, end_date)`` strings
                        in ``YYYY-MM-DD`` format.
            score_ratio: Optional ratio filter, e.g.
                         ``{"good": 0.7, "bad": 0.3}``.
                         The scraper will first collect **all** reviews up to
                         ``max_reviews``, then sample to match the ratio.
            use_h5: If ``True``, use the mobile (H5) page instead of PC.
            timeout: Page-load timeout in ms.

        Returns:
            Flat list of parsed review dicts.
        """
        url = (JD_H5_ITEM_URL if use_h5 else JD_PC_ITEM_URL).format(product_id=product_id)

        logger.info("Playwright scrape start: %s (h5=%s, max=%d)", product_id, use_h5, max_reviews)

        parsed_cookies = _parse_cookie_string(cookies) if cookies else []

        with sync_playwright() as p:
            browser = _launch_browser(p, self.headless, self.slow_mo)
            context = browser.new_context(
                viewport=self.viewport,
                user_agent=_random_ua(),
                locale="zh-CN",
                timezone_id="Asia/Shanghai",
            )

            # Inject cookies before any navigation
            if parsed_cookies:
                context.add_cookies(parsed_cookies)
                logger.info("Injected %d cookie(s).", len(parsed_cookies))

            page = context.new_page()

            # Intercept API responses for richer data (optional fallback)
            intercepted_reviews: List[Dict[str, Any]] = []
            page.on("response", lambda resp: _intercept_comment_api(resp, intercepted_reviews))

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=timeout)
                page.wait_for_load_state("networkidle", timeout=timeout)
            except Exception as exc:
                logger.warning("Page load timeout/exception: %s — continuing anyway.", exc)

            # If redirected to login, warn and bail early
            if _is_login_page(page):
                logger.error(
                    "Redirected to JD login page. "
                    "Provide valid cookies from a logged-in browser, "
                    "or run from an IP with lower risk profile."
                )
                browser.close()
                return []

            # Scroll to comment section and trigger loading
            reviews = self._extract_reviews_from_page(
                page,
                product_id,
                max_reviews,
                date_range,
                timeout,
            )

            # If DOM extraction yielded little/nothing, try intercepted API data
            if len(reviews) < 10 and intercepted_reviews:
                logger.info("DOM extraction yielded %d reviews; using %d intercepted API reviews.",
                            len(reviews), len(intercepted_reviews))
                reviews = intercepted_reviews

            browser.close()

        # Apply score-ratio sampling if requested
        if score_ratio:
            reviews = _apply_score_ratio(reviews, score_ratio, max_reviews)
        elif len(reviews) > max_reviews:
            reviews = reviews[:max_reviews]

        # Enforce max_reviews final cap
        if len(reviews) > max_reviews:
            reviews = reviews[:max_reviews]

        logger.info("Playwright scrape done for %s: %d reviews collected.", product_id, len(reviews))
        return reviews

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _extract_reviews_from_page(
        self,
        page: Page,
        product_id: str,
        max_reviews: int,
        date_range: Optional[Tuple[str, str]],
        timeout: int,
    ) -> List[Dict[str, Any]]:
        """Scroll, paginate, and extract reviews from rendered DOM."""
        reviews: List[Dict[str, Any]] = []

        # Try to click the "商品评价" tab
        clicked = self._click_comment_tab(page)
        if clicked:
            try:
                page.wait_for_timeout(2000)
                # Wait for comment items to appear
                page.wait_for_selector(COMMENT_LIST_SELECTOR, timeout=10000)
            except Exception:
                logger.warning("Comment items did not appear after clicking tab.")

        # Scroll to comment section to ensure lazy-loaded content
        _scroll_to_comments(page)
        page.wait_for_timeout(1500)

        page_num = 1
        while len(reviews) < max_reviews:
            items = page.locator(COMMENT_LIST_SELECTOR).all()
            logger.debug("Page %d: found %d comment item(s).", page_num, len(items))

            if not items:
                # Sometimes JD hides items behind a different class — try fallbacks
                for sel in COMMENT_ITEM_SELECTORS:
                    items = page.locator(sel).all()
                    if items:
                        logger.debug("Fallback selector '%s' matched %d items.", sel, len(items))
                        break

            new_in_page = 0
            for item in items:
                review = _parse_comment_from_dom(item)
                if not review:
                    continue

                # Inject product_id
                review["product_id"] = product_id

                # Date filter
                if date_range and not _in_date_range(review.get("creation_time", ""), date_range):
                    continue

                # Deduplicate by review_id
                if any(r.get("review_id") == review.get("review_id") for r in reviews):
                    continue

                reviews.append(review)
                new_in_page += 1
                if len(reviews) >= max_reviews:
                    break

            logger.info("Page %d: extracted %d new reviews (total %d).", page_num, new_in_page, len(reviews))

            if len(reviews) >= max_reviews:
                break

            # Attempt to click next page
            has_next = self._click_next_page(page)
            if not has_next:
                logger.info("No next page button found — stopping pagination.")
                break

            # Wait for page transition
            page.wait_for_timeout(2500)
            # Guard against infinite loops: if no new items after 3 pages, stop
            if page_num > 3 and new_in_page == 0:
                logger.warning("No new reviews in last page — stopping to avoid loop.")
                break

            page_num += 1

        return reviews

    def _click_comment_tab(self, page: Page) -> bool:
        """Try to click the '商品评价' tab; return True if clicked."""
        for sel in COMMENT_TAB_SELECTORS:
            loc = page.locator(sel)
            if loc.count() > 0 and loc.first.is_visible():
                try:
                    loc.first.click()
                    logger.debug("Clicked comment tab via selector: %s", sel)
                    return True
                except Exception as exc:
                    logger.debug("Failed to click comment tab '%s': %s", sel, exc)
        logger.debug("No clickable comment tab found.")
        return False

    def _click_next_page(self, page: Page) -> bool:
        """Try to click the next-page button; return True if clicked."""
        for sel in NEXT_PAGE_SELECTORS:
            loc = page.locator(sel)
            if loc.count() == 0:
                continue
            btn = loc.first
            if not btn.is_visible():
                continue
            # Check if disabled
            cls = btn.get_attribute("class") or ""
            if "disabled" in cls or "ui-pager-next-disabled" in cls:
                continue
            try:
                btn.click()
                logger.debug("Clicked next page via selector: %s", sel)
                return True
            except Exception as exc:
                logger.debug("Failed to click next '%s': %s", sel, exc)
        return False


# ---------------------------------------------------------------------------
# Browser launch helper (with system-browser fallback)
# ---------------------------------------------------------------------------

def _find_system_browser() -> Optional[str]:
    """Search PATH for a usable Chrome/Chromium/Edge binary."""
    candidates = [
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "microsoft-edge",
        "msedge",
    ]
    for name in candidates:
        path = shutil.which(name)
        if path:
            logger.info("Found system browser: %s", path)
            return path
    return None


def _launch_browser(p, headless: bool, slow_mo: int):
    """Launch Chromium via Playwright, falling back to system browser if needed."""
    try:
        # Try Playwright's bundled chromium first
        return p.chromium.launch(headless=headless, slow_mo=slow_mo)
    except Exception as exc:
        logger.warning("Playwright bundled chromium launch failed: %s", exc)

    # Fallback: use system-installed browser
    sys_path = _find_system_browser()
    if sys_path:
        logger.info("Launching system browser: %s", sys_path)
        return p.chromium.launch(
            headless=headless,
            slow_mo=slow_mo,
            executable_path=sys_path,
        )

    raise RuntimeError(
        "No Chromium browser found. "
        "Install via: playwright install chromium  "
        "Or install system Chrome/Chromium and ensure it's in PATH."
    )


# ---------------------------------------------------------------------------
# Cookie helpers
# ---------------------------------------------------------------------------

def _parse_cookie_string(cookie_str: str) -> List[Dict[str, Any]]:
    """Convert a browser cookie-copy string into Playwright cookie dicts.

    Example input::

        pt_key=AAJxxx; pt_pin=jd_xxxxx; ...

    Playwright expects::

        {"name": "pt_key", "value": "AAJxxx", "domain": ".jd.com", "path": "/"}
    """
    cookies: List[Dict[str, Any]] = []
    if not cookie_str:
        return cookies

    for part in cookie_str.split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        name, _, value = part.partition("=")
        name = name.strip()
        value = value.strip()
        if name:
            cookies.append({
                "name": name,
                "value": value,
                "domain": ".jd.com",
                "path": "/",
            })

    return cookies


# ---------------------------------------------------------------------------
# DOM parsing helpers
# ---------------------------------------------------------------------------

def _parse_comment_from_dom(item: Locator) -> Optional[Dict[str, Any]]:
    """Extract a review dict from a single DOM comment-item locator.

    Handles JD's somewhat volatile class naming by trying several
    attribute / inner-text patterns.
    """
    try:
        # Review ID — often in data-guid or data-sku
        review_id = item.get_attribute("data-guid") or item.get_attribute("data-sku") or ""

        # Nickname
        nickname_sel = item.locator(".user-info .nickname, .user-info .user-name, .nickname, .user-name").first
        nickname = nickname_sel.inner_text().strip() if nickname_sel.count() > 0 else "匿名用户"

        # Content
        content_sel = item.locator(".comment-con p, .comment-con, .comment-content, .p-comment").first
        content = content_sel.inner_text().strip() if content_sel.count() > 0 else ""

        # Score (stars)
        score = _extract_score_from_dom(item)

        # Creation time
        time_sel = item.locator(".time, .comment-time, .order-info .time, .comment-message .time").first
        creation_time = time_sel.inner_text().strip() if time_sel.count() > 0 else ""

        # Product color / size (variant info)
        variant_sel = item.locator(".order-info, .product-info").first
        variant_text = variant_sel.inner_text().strip() if variant_sel.count() > 0 else ""

        # Images
        img_tags = item.locator("img").all()
        image_urls: List[str] = []
        for img in img_tags:
            src = img.get_attribute("src") or img.get_attribute("data-src") or ""
            if src and src.startswith("http"):
                image_urls.append(src)

        # Useful count (thumbs-up)
        useful_sel = item.locator(".useful-count, .useful, .j-nice").first
        useful_text = useful_sel.inner_text().strip() if useful_sel.count() > 0 else "0"
        useful_count = _extract_int(useful_text)

        # Reply count
        reply_sel = item.locator(".reply-count, .reply").first
        reply_text = reply_sel.inner_text().strip() if reply_sel.count() > 0 else "0"
        reply_count = _extract_int(reply_text)

        is_anonymous = nickname in ("", "匿名用户", "京东用户", "***")

        return {
            "product_id": "",
            "review_id": review_id,
            "nickname": nickname or "匿名用户",
            "content": content,
            "score": score,
            "creation_time": creation_time,
            "product_color": variant_text or None,
            "product_size": None,
            "useful_count": useful_count,
            "image_count": len(image_urls),
            "image_urls": image_urls,
            "reply_count": reply_count,
            "is_anonymous": is_anonymous,
        }
    except Exception as exc:
        logger.debug("DOM parse failed for comment item: %s", exc)
        return None


def _extract_score_from_dom(item: Locator) -> int:
    """Try to determine star rating (1–5) from DOM classes."""
    cls = item.get_attribute("class") or ""
    for pattern, score in STAR_CLASS_PATTERNS:
        if pattern in cls:
            return score

    # Fallback: look for star images or text like "5星"
    star_sel = item.locator(".star-num, .star, .score").first
    if star_sel.count() > 0:
        text = star_sel.inner_text().strip()
        m = re.search(r"(\d)", text)
        if m:
            return int(m.group(1))

    # Default to 5 if we can't tell
    return 5


def _extract_int(text: str) -> int:
    """Pull the first integer out of a text fragment."""
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else 0


# ---------------------------------------------------------------------------
# Network interception
# ---------------------------------------------------------------------------

def _intercept_comment_api(response: Any, store: List[Dict[str, Any]]) -> None:
    """Playwright response handler: sniff comment API calls for JSON data."""
    url = response.url
    if not JD_COMMENT_API_PATTERN.search(url):
        return
    try:
        if response.status == 200:
            # JD sometimes returns JSONP
            text = response.text()
            data = _extract_json_from_jsonp(text)
            if data:
                parsed = parse_comments(data)
                store.extend(parsed)
                logger.debug("Intercepted %d reviews from network API.", len(parsed))
    except Exception as exc:
        logger.debug("Network intercept error: %s", exc)


def _extract_json_from_jsonp(text: str) -> Optional[Dict[str, Any]]:
    """Strip JSONP wrapper and parse inner JSON."""
    import json
    text = text.strip()
    if text.startswith("fetchJSON_comment98("):
        # Remove wrapper function call
        inner = text[len("fetchJSON_comment98("):]
        if inner.endswith(")"):
            inner = inner[:-1]
        if inner.endswith(";"):
            inner = inner[:-1]
        try:
            return json.loads(inner)
        except json.JSONDecodeError:
            pass
    # Plain JSON fallback
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------------------
# Page helpers
# ---------------------------------------------------------------------------

def _is_login_page(page: Page) -> bool:
    """Heuristic: detect if we landed on JD login page."""
    url = page.url
    title = page.title()
    return "passport" in url or "login" in url.lower() or "登录" in title


def _scroll_to_comments(page: Page) -> None:
    """Scroll the page to bring comment section into view."""
    # Try scrolling to #comment anchor
    try:
        comment_anchor = page.locator("#comment, #J-comment").first
        if comment_anchor.count() > 0:
            comment_anchor.scroll_into_view_if_needed()
            return
    except Exception:
        pass

    # Fallback: scroll down in increments
    for _ in range(6):
        page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
        page.wait_for_timeout(400)


def _random_ua() -> str:
    """Return a random modern browser User-Agent."""
    pool = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    ]
    return random.choice(pool)


# ---------------------------------------------------------------------------
# Filtering helpers
# ---------------------------------------------------------------------------

def _in_date_range(date_str: str, date_range: Tuple[str, str]) -> bool:
    """Check if ``date_str`` falls within ``(start, end)`` (inclusive)."""
    if not date_str:
        return True
    start_str, end_str = date_range
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%Y/%m/%d %H:%M:%S"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            start_dt = datetime.strptime(start_str, "%Y-%m-%d")
            end_dt = datetime.strptime(end_str, "%Y-%m-%d")
            return start_dt <= dt <= end_dt
        except ValueError:
            continue
    return True  # if unparseable, keep it


def _apply_score_ratio(
    reviews: List[Dict[str, Any]],
    score_ratio: Dict[str, float],
    max_total: int,
) -> List[Dict[str, Any]]:
    """Sample reviews to match a target score ratio.

    Args:
        reviews: Full pool of reviews.
        score_ratio: e.g. ``{"good": 0.7, "bad": 0.3}``.
                     ``good`` = score 4–5, ``bad`` = score 1–2, ``medium`` = 3.
        max_total: Absolute cap.

    Returns:
        Sampled subset.
    """
    # Categorise
    good = [r for r in reviews if isinstance(r.get("score"), int) and r["score"] >= 4]
    medium = [r for r in reviews if isinstance(r.get("score"), int) and r["score"] == 3]
    bad = [r for r in reviews if isinstance(r.get("score"), int) and r["score"] <= 2]
    unknown = [r for r in reviews if not isinstance(r.get("score"), int)]

    # Normalise ratios
    total_ratio = sum(score_ratio.values())
    if total_ratio == 0:
        return reviews[:max_total]

    good_target = int(max_total * score_ratio.get("good", 0) / total_ratio)
    medium_target = int(max_total * score_ratio.get("medium", 0) / total_ratio)
    bad_target = int(max_total * score_ratio.get("bad", 0) / total_ratio)

    # Fill from categories
    result: List[Dict[str, Any]] = []
    result.extend(good[:good_target])
    result.extend(medium[:medium_target])
    result.extend(bad[:bad_target])

    # If we have room left, fill with unknown / remainder
    remaining = max_total - len(result)
    if remaining > 0:
        used_ids = {id(r) for r in result}
        for r in reviews:
            if id(r) not in used_ids:
                result.append(r)
                remaining -= 1
                if remaining <= 0:
                    break

    return result
