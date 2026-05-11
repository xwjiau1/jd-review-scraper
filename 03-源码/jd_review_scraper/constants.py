"""Constants and default configuration for jd-review-scraper."""

from typing import Dict, List

# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
JD_COMMENT_API = "https://club.jd.com/comment/productPageComments.action"
JD_ITEM_REFERER = "https://item.jd.com/"

# ---------------------------------------------------------------------------
# User-Agent rotation pool (10 mainstream browsers)
# ---------------------------------------------------------------------------
USER_AGENT_POOL: List[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

# ---------------------------------------------------------------------------
# Review type mapping for score parameter
# score: 0=all, 1=bad, 2=medium, 3=good, 5=picture
# ---------------------------------------------------------------------------
REVIEW_TYPE_MAP: Dict[str, int] = {
    "all": 0,
    "good": 3,
    "medium": 2,
    "bad": 1,
    "picture": 5,
}

# ---------------------------------------------------------------------------
# Default configuration
# ---------------------------------------------------------------------------
DEFAULT_CONFIG = {
    "max_pages": 50,
    "page_size": 10,
    "sort_type": 5,          # 5=default, 6=time
    "min_interval": 1.0,     # seconds
    "max_interval": 3.0,     # seconds
    "rate_limit_interval_min": 5.0,
    "rate_limit_interval_max": 10.0,
    "max_retries": 3,
    "timeout": 15,
    "backoff_base": 2.0,
}
