"""Public API — agent-friendly entry points for jd-review-scraper."""

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from .output import generate_summary, to_csv, to_json
from .playwright_scraper import PlaywrightScraper
from .scraper import ReviewScraper

logger = logging.getLogger(__name__)

__all__ = [
    "scrape_reviews",
    "scrape_product_reviews",
    "scrape_shop_reviews",
]


# ---------------------------------------------------------------------------
# New unified API (JD-002)
# ---------------------------------------------------------------------------

def scrape_reviews(
    product_ids: List[str],
    cookies: Optional[str] = None,
    max_total: int = 500,
    date_range: Optional[Tuple[str, str]] = None,
    score_ratio: Optional[Dict[str, float]] = None,
    strategy: str = "playwright",
    output_format: str = "json",
    output_path: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    use_h5: bool = False,
) -> Dict[str, Any]:
    """Scrape JD product reviews with automatic strategy selection.

    This is the **primary agent-facing function** for JD-002.

    Args:
        product_ids: List of JD product SKUs.
        cookies: Cookie string copied from a logged-in browser
                 (e.g. ``"pt_key=xxx; pt_pin=xxx; ..."``).
                 **Required for cloud-server environments** — without it
                 JD will redirect to login or return "系统繁忙".
        max_total: Hard cap on total reviews across all products (default 500).
        date_range: Optional ``(start_date, end_date)`` strings
                    in ``YYYY-MM-DD`` format.
        score_ratio: Optional ratio filter, e.g.
                     ``{"good": 0.7, "bad": 0.3}``.
                     Applied after collection to sample a subset
                     matching the desired sentiment distribution.
        strategy: ``"playwright"`` | ``"api"`` | ``"auto"``.
                  ``playwright`` uses browser automation (recommended).
                  ``api`` uses direct HTTP requests (faster, but more
                  likely to be blocked without a clean IP).
                  ``auto`` tries API first, falls back to Playwright.
        output_format: ``"json"`` or ``"csv"`` — used when ``output_path`` is set.
        output_path: File path to save results.  If ``None``, results are
                     returned in-memory only.
        config: Optional custom scraper configuration dict (legacy).
        use_h5: Use JD mobile (H5) pages instead of PC pages
                (sometimes has different anti-spider behaviour).

    Returns:
        Dict with keys:

        - ``reviews``: flat list of review dicts
        - ``summary``: statistical summary dict
        - ``meta``: metadata about the scrape

    Example::

        >>> result = scrape_reviews(
        ...     product_ids=["100008054085", "100132064949"],
        ...     cookies="pt_key=xxx; pt_pin=xxx",
        ...     max_total=500,
        ...     date_range=("2026-01-01", "2026-05-08"),
        ...     score_ratio={"good": 0.6, "bad": 0.4},
        ...     strategy="playwright",
        ...     output_format="json",
        ...     output_path="./jd_reviews.json",
        ... )
        >>> len(result["reviews"])
        500
    """
    if not product_ids:
        logger.warning("scrape_reviews called with empty product_ids.")
        return {"reviews": [], "summary": generate_summary([]), "meta": {"error": "empty product_ids"}}

    # Strategy dispatch
    all_reviews: List[Dict[str, Any]] = []
    meta: Dict[str, Any] = {
        "strategy": strategy,
        "product_ids": product_ids,
        "requested_max": max_total,
        "cookies_provided": bool(cookies),
    }

    if strategy == "playwright":
        all_reviews = _scrape_via_playwright(
            product_ids, cookies, max_total, date_range, score_ratio, use_h5
        )
    elif strategy == "api":
        all_reviews = _scrape_via_api(
            product_ids, cookies, max_total, date_range, score_ratio, config
        )
    elif strategy == "auto":
        all_reviews = _scrape_auto(
            product_ids, cookies, max_total, date_range, score_ratio, config, use_h5
        )
    else:
        logger.warning("Unknown strategy '%s' — defaulting to playwright.", strategy)
        all_reviews = _scrape_via_playwright(
            product_ids, cookies, max_total, date_range, score_ratio, use_h5
        )

    meta["total_collected"] = len(all_reviews)

    # Optional persistence
    if output_path:
        _save(all_reviews, output_path, output_format)
        meta["output_path"] = output_path
        meta["output_format"] = output_format

    summary = generate_summary(all_reviews)

    return {
        "reviews": all_reviews,
        "summary": summary,
        "meta": meta,
    }


# ---------------------------------------------------------------------------
# Legacy API (kept for backward compatibility)
# ---------------------------------------------------------------------------

def scrape_product_reviews(
    product_ids: List[str],
    max_pages: int = 50,
    review_type: str = "all",
    output_format: str = "json",
    output_path: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Scrape reviews for one or more products and optionally persist results.

    This is the primary agent-facing function.

    Args:
        product_ids: List of JD product SKUs.
        max_pages: Max pages per product (default 50).
        review_type: ``"all"`` | ``"good"`` | ``"medium"`` | ``"bad"`` | ``"picture"``.
        output_format: ``"json"`` or ``"csv"`` — used only when ``output_path`` is set.
        output_path: File path to save results.  If ``None``, results are returned
                     in-memory only.
        config: Optional custom scraper configuration dict.

    Returns:
        Flat list of review dicts from all products.

    Example::

        >>> reviews = scrape_product_reviews(
        ...     product_ids=["100008054085"],
        ...     max_pages=10,
        ...     output_format="json",
        ...     output_path="./reviews.json",
        ... )
    """
    if not product_ids:
        logger.warning("scrape_product_reviews called with empty product_ids.")
        return []

    scraper = ReviewScraper(config=config)
    all_reviews: List[Dict[str, Any]] = []

    for pid in product_ids:
        reviews = scraper.scrape_product(pid, max_pages=max_pages, review_type=review_type)
        all_reviews.extend(reviews)

    logger.info("Grand total across %d product(s): %d reviews.", len(product_ids), len(all_reviews))

    # Optional persistence
    if output_path:
        _save(all_reviews, output_path, output_format)

    return all_reviews


def scrape_shop_reviews(
    shop_id: str,
    max_pages_per_product: int = 50,
    review_type: str = "all",
    output_format: str = "json",
    output_path: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Stub for shop-wide scraping.

    .. note::
       MVP does **not** support automatic shop product enumeration.
       This function returns an empty list and logs guidance.

    Args:
        shop_id: JD shop identifier.
        max_pages_per_product: Per-product page limit.
        review_type: Review filter type.
        output_format: ``"json"`` or ``"csv"``.
        output_path: Optional save path.
        config: Optional custom configuration.

    Returns:
        Empty list (MVP stub).
    """
    logger.warning(
        "scrape_shop_reviews is a stub in MVP. "
        "Use scrape_reviews(product_ids=[...]) with explicit SKUs instead."
    )
    return []


# ---------------------------------------------------------------------------
# Strategy dispatch helpers
# ---------------------------------------------------------------------------

def _scrape_via_playwright(
    product_ids: List[str],
    cookies: Optional[str],
    max_total: int,
    date_range: Optional[Tuple[str, str]],
    score_ratio: Optional[Dict[str, float]],
    use_h5: bool,
) -> List[Dict[str, Any]]:
    """Internal: Playwright browser automation scrape."""
    scraper = PlaywrightScraper()
    all_reviews: List[Dict[str, Any]] = []

    # Distribute max_total across products (equal split, with remainder to first)
    per_product = max_total // len(product_ids)
    remainder = max_total % len(product_ids)

    for idx, pid in enumerate(product_ids):
        quota = per_product + (1 if idx == 0 else 0)
        if quota <= 0:
            break

        reviews = scraper.scrape(
            product_id=pid,
            cookies=cookies,
            max_reviews=quota,
            date_range=date_range,
            score_ratio=None,  # ratio applied globally after collection
            use_h5=use_h5,
        )
        all_reviews.extend(reviews)
        logger.info("Playwright: product %s -> %d reviews (quota %d).", pid, len(reviews), quota)

    # Apply score ratio globally if requested
    if score_ratio and all_reviews:
        from .playwright_scraper import _apply_score_ratio
        all_reviews = _apply_score_ratio(all_reviews, score_ratio, max_total)

    return all_reviews[:max_total]


def _scrape_via_api(
    product_ids: List[str],
    cookies: Optional[str],
    max_total: int,
    date_range: Optional[Tuple[str, str]],
    score_ratio: Optional[Dict[str, float]],
    config: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Internal: Direct API scrape with cookie injection."""
    from .anti_spider import AntiSpider
    from .parser import parse_comments
    from .constants import REVIEW_TYPE_MAP

    cfg = config or {}
    anti = AntiSpider(config=cfg, cookies=cookies)
    all_reviews: List[Dict[str, Any]] = []

    per_product = max_total // len(product_ids)
    remainder = max_total % len(product_ids)

    for idx, pid in enumerate(product_ids):
        quota = per_product + (1 if idx == 0 else 0)
        if quota <= 0:
            break

        score = 0  # all reviews
        for page in range(50):  # safety cap
            url = (
                f"https://club.jd.com/comment/productPageComments.action?"
                f"productId={pid}"
                f"&score={score}"
                f"&sortType={cfg.get('sort_type', 5)}"
                f"&page={page}"
                f"&pageSize={cfg.get('page_size', 10)}"
                f"&isShadowSku=0&fold=1"
            )
            try:
                resp = anti.request(url)
                text = resp.text
                # Handle JSONP
                data = _extract_jsonp(text)
                if not data:
                    logger.warning("API: non-JSONP response for %s page %d", pid, page)
                    break
                page_reviews = parse_comments(data)
            except Exception as exc:
                logger.error("API: failed to fetch %s page %d: %s", pid, page, exc)
                break

            if not page_reviews:
                break

            for r in page_reviews:
                r["product_id"] = pid
                if date_range and not _in_date_range(r.get("creation_time", ""), date_range):
                    continue
                all_reviews.append(r)
                if len(all_reviews) >= max_total:
                    break

            if len(all_reviews) >= max_total:
                break

        logger.info("API: product %s -> accumulated %d reviews.", pid, len(all_reviews))
        if len(all_reviews) >= max_total:
            break

    if score_ratio and all_reviews:
        from .playwright_scraper import _apply_score_ratio
        all_reviews = _apply_score_ratio(all_reviews, score_ratio, max_total)

    return all_reviews[:max_total]


def _scrape_auto(
    product_ids: List[str],
    cookies: Optional[str],
    max_total: int,
    date_range: Optional[Tuple[str, str]],
    score_ratio: Optional[Dict[str, float]],
    config: Optional[Dict[str, Any]],
    use_h5: bool,
) -> List[Dict[str, Any]]:
    """Internal: try API first, fall back to Playwright if blocked."""
    logger.info("Auto strategy: attempting API mode first …")
    try:
        reviews = _scrape_via_api(product_ids, cookies, max_total, date_range, score_ratio, config)
        if reviews:
            logger.info("Auto strategy: API succeeded with %d reviews.", len(reviews))
            return reviews
    except Exception as exc:
        logger.info("Auto strategy: API failed (%s) — falling back to Playwright …", exc)

    logger.info("Auto strategy: falling back to Playwright …")
    return _scrape_via_playwright(product_ids, cookies, max_total, date_range, score_ratio, use_h5)


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def _extract_jsonp(text: str) -> Optional[Dict[str, Any]]:
    """Strip JSONP wrapper and parse inner JSON."""
    import json
    text = text.strip()
    if text.startswith("fetchJSON_comment98("):
        inner = text[len("fetchJSON_comment98("):]
        if inner.endswith(")"):
            inner = inner[:-1]
        if inner.endswith(";"):
            inner = inner[:-1]
        try:
            return json.loads(inner)
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _in_date_range(date_str: str, date_range: Tuple[str, str]) -> bool:
    """Check if date_str falls within date_range (inclusive)."""
    from datetime import datetime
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
    return True


# ---------------------------------------------------------------------------
# Persistence helper (legacy)
# ---------------------------------------------------------------------------

def _save(reviews: List[Dict[str, Any]], output_path: str, output_format: str) -> None:
    """Persist reviews to disk in the requested format."""
    dir_name = os.path.dirname(output_path)
    if dir_name:
        os.makedirs(dir_name, exist_ok=True)

    fmt = output_format.lower().strip()
    if fmt == "csv":
        to_csv(reviews, output_path)
    else:
        to_json(reviews, output_path)

    summary = generate_summary(reviews)
    logger.info("Summary after save: %s", summary)
