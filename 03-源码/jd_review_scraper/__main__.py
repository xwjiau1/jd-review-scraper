"""CLI entry point for jd-review-scraper."""

import argparse
import json
import logging
import sys
from typing import List

from . import scrape_product_reviews, scrape_shop_reviews
from .output import generate_summary

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _comma_split(value: str) -> List[str]:
    """Split comma-separated string into stripped tokens."""
    return [v.strip() for v in value.split(",") if v.strip()]


def build_parser() -> argparse.ArgumentParser:
    """Build and return the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="jd_review_scraper",
        description="Scrape JD (Jingdong) product reviews and export structured data.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scrape a single product, save as JSON
  python -m jd_review_scraper --product-ids 100008054085 --output ./reviews.json

  # Scrape multiple products, CSV output
  python -m jd_review_scraper --product-ids 100008054085,100016647456 --format csv --output ./reviews.csv

  # Only bad reviews, 10 pages max
  python -m jd_review_scraper --product-ids 100008054085 --review-type bad --pages 10 --output ./bad_reviews.json

  # Shop mode (stub — returns empty, warns user to use product IDs)
  python -m jd_review_scraper --shop-id 1000004123 --pages 50 --output ./shop_reviews.json
        """,
    )

    # Input group
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--product-ids",
        type=str,
        metavar="IDS",
        help="Comma-separated JD product SKU list (e.g. 100008054085,100016647456).",
    )
    input_group.add_argument(
        "--shop-id",
        type=str,
        metavar="SHOP_ID",
        help="JD shop ID (MVP stub — falls back to manual product IDs).",
    )

    # Options
    parser.add_argument(
        "--pages",
        type=int,
        default=50,
        metavar="N",
        help="Max pages per product (default: 50).",
    )
    parser.add_argument(
        "--review-type",
        type=str,
        default="all",
        choices=["all", "good", "medium", "bad", "picture"],
        help="Comment filter type (default: all).",
    )
    parser.add_argument(
        "--format",
        type=str,
        default="json",
        choices=["json", "csv"],
        dest="output_format",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--output",
        type=str,
        metavar="PATH",
        help="Output file path (default: print summary to stdout).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress non-error log output.",
    )

    return parser


def main(argv: List[str] = sys.argv[1:]) -> int:
    """CLI main function.

    Returns:
        Exit code (0 = success, 1 = error).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    if args.shop_id:
        logger.info("Shop mode requested (stub). shop_id=%s", args.shop_id)
        reviews = scrape_shop_reviews(
            shop_id=args.shop_id,
            max_pages_per_product=args.pages,
            review_type=args.review_type,
            output_format=args.output_format,
            output_path=args.output,
        )
    else:
        product_ids = _comma_split(args.product_ids)
        if not product_ids:
            logger.error("No valid product IDs found in: %s", args.product_ids)
            return 1

        logger.info("Product mode. IDs=%s pages=%d type=%s", product_ids, args.pages, args.review_type)
        reviews = scrape_product_reviews(
            product_ids=product_ids,
            max_pages=args.pages,
            review_type=args.review_type,
            output_format=args.output_format,
            output_path=args.output,
        )

    # ------------------------------------------------------------------
    # Summary output
    # ------------------------------------------------------------------
    summary = generate_summary(reviews)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())
