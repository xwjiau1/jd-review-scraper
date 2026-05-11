"""Core scraping engine for JD product comments."""

import logging
import time
from typing import Any, Dict, List, Optional

from .anti_spider import AntiSpider
from .constants import DEFAULT_CONFIG, JD_COMMENT_API, REVIEW_TYPE_MAP
from .output import generate_summary, to_csv, to_json
from .parser import parse_comments
from .shop_api import get_shop_products

logger = logging.getLogger(__name__)


class ReviewScraper:
    """High-level scraper for JD product reviews.

    Usage::

        scraper = ReviewScraper()
        reviews = scraper.scrape_product("100008054085", max_pages=10)
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config = config or DEFAULT_CONFIG.copy()
        self.anti_spider = AntiSpider(config=self.config)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def scrape_product(
        self,
        product_id: str,
        max_pages: Optional[int] = None,
        review_type: str = "all",
    ) -> List[Dict[str, Any]]:
        """Scrape all comments for a single product.

        Args:
            product_id: JD product SKU (e.g. ``"100008054085"``).
            max_pages: Maximum pages to fetch (default from config, usually 50).
            review_type: ``"all"``, ``"good"``, ``"medium"``, ``"bad"``, ``"picture"``.

        Returns:
            Flat list of parsed review dicts.
        """
        max_pages = max_pages or self.config.get("max_pages", 50)
        score = REVIEW_TYPE_MAP.get(review_type, 0)
        reviews: List[Dict[str, Any]] = []

        logger.info("Starting scrape for product %s (type=%s, max_pages=%d)", product_id, review_type, max_pages)

        for page in range(max_pages):
            url = self._build_comment_url(product_id, page, score)
            logger.debug("Fetching page %d: %s", page, url)

            try:
                response = self.anti_spider.request(url)
                data = response.json()
            except Exception as exc:
                logger.error("Failed to fetch/parse page %d for product %s: %s", page, product_id, exc)
                break

            page_reviews = parse_comments(data)
            if not page_reviews:
                logger.info("No more reviews at page %d — stopping.", page)
                break

            # Inject product_id into each review (parser may already set it)
            for r in page_reviews:
                r["product_id"] = product_id

            reviews.extend(page_reviews)
            logger.info("Product %s page %d: +%d reviews (total so far: %d)", product_id, page, len(page_reviews), len(reviews))

            # Early termination guard: if page returned fewer than page_size items
            # we are likely at the end, but JD sometimes returns exactly 10 on last
            # page too, so we still rely on empty-break above.

        logger.info("Finished product %s: %d total reviews.", product_id, len(reviews))
        return reviews

    def scrape_shop(
        self,
        shop_id: str,
        max_pages_per_product: Optional[int] = None,
        review_type: str = "all",
    ) -> List[Dict[str, Any]]:
        """Scrape reviews for all products in a shop.

        .. note::
           MVP fallback: auto-discovery of shop products is **not**
           implemented.  The caller receives an empty list and a log
           message directing them to use explicit ``product_ids``.

        Args:
            shop_id: JD shop identifier.
            max_pages_per_product: Per-product page limit.
            review_type: Review filter type.

        Returns:
            Combined list of reviews (empty in MVP unless shop API is wired).
        """
        product_ids = get_shop_products(shop_id)
        if not product_ids:
            logger.warning(
                "scrape_shop(%s) yielded no product_ids — returning empty list. "
                "Use scrape_product() with explicit product_ids instead.",
                shop_id,
            )
            return []

        all_reviews: List[Dict[str, Any]] = []
        for pid in product_ids:
            reviews = self.scrape_product(pid, max_pages_per_product, review_type)
            all_reviews.extend(reviews)
            # Brief pause between products to avoid burst pattern
            time.sleep(1.0)

        return all_reviews

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_comment_url(self, product_id: str, page: int, score: int) -> str:
        """Construct JD comment API URL."""
        return (
            f"{JD_COMMENT_API}?"
            f"productId={product_id}"
            f"&score={score}"
            f"&sortType={self.config.get('sort_type', 5)}"
            f"&page={page}"
            f"&pageSize={self.config.get('page_size', 10)}"
            f"&isShadowSku=0"
            f"&fold=1"
        )
