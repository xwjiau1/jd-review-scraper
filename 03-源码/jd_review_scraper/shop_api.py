"""Shop-level product list retrieval — stub for MVP.

JD does **not** expose an official public API for listing all products in a
shop.  Real implementations would need to scrape the shop’s HTML pages or
use an internal/search endpoint, both of which are fragile and beyond MVP
scope.

This module therefore provides a transparent stub that guides the caller
toward the supported ``product_ids`` workflow.
"""

import logging
from typing import List

logger = logging.getLogger(__name__)


def get_shop_products(shop_id: str) -> List[str]:
    """Return an empty list and log guidance.

    Args:
        shop_id: JD shop identifier.

    Returns:
        Empty list.  The caller should fall back to explicit ``product_ids``.
    """
    logger.warning(
        "Shop product-list auto-discovery is not supported in MVP. "
        "Please provide explicit product_ids for shop %s.",
        shop_id,
    )
    return []
