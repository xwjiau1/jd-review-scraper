"""Output formatters: JSON, CSV, and statistical summary."""

import json
import logging
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


def to_json(reviews: List[Dict[str, Any]], filepath: str) -> None:
    """Save review list to a JSON file with UTF-8 encoding and indentation.

    Args:
        reviews: List of review dicts.
        filepath: Destination file path.
    """
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(reviews, f, ensure_ascii=False, indent=2)
    logger.info("Saved %d reviews to JSON: %s", len(reviews), filepath)


def to_csv(reviews: List[Dict[str, Any]], filepath: str) -> None:
    """Save review list to a CSV file with BOM for Excel compatibility.

    Args:
        reviews: List of review dicts.
        filepath: Destination file path.
    """
    if not reviews:
        # Write empty DataFrame with standard columns so the file isn't completely blank
        columns = [
            "product_id", "review_id", "nickname", "content", "score",
            "creation_time", "product_color", "product_size", "useful_count",
            "image_count", "image_urls", "reply_count", "is_anonymous",
        ]
        pd.DataFrame(columns=columns).to_csv(filepath, index=False, encoding="utf-8-sig")
        logger.info("Saved empty review CSV (headers only): %s", filepath)
        return

    df = pd.DataFrame(reviews)
    df.to_csv(filepath, index=False, encoding="utf-8-sig")
    logger.info("Saved %d reviews to CSV: %s", len(reviews), filepath)


def generate_summary(reviews: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate a statistical summary of the collected reviews.

    Returns a dict with:
      - total: total review count
      - avg_score: average score (0.0 if none)
      - score_distribution: {1: n1, 2: n2, …, 5: n5}
      - with_image: count of reviews containing images
      - anonymous_count: count of anonymous reviews
      - reply_count_total: total number of replies across all reviews
    """
    total = len(reviews)
    if total == 0:
        return {
            "total": 0,
            "avg_score": 0.0,
            "score_distribution": {i: 0 for i in range(1, 6)},
            "with_image": 0,
            "anonymous_count": 0,
            "reply_count_total": 0,
        }

    scores: List[int] = []
    for r in reviews:
        s = r.get("score")
        if isinstance(s, int):
            scores.append(s)

    score_distribution: Dict[int, int] = {i: 0 for i in range(1, 6)}
    for s in scores:
        if 1 <= s <= 5:
            score_distribution[s] += 1

    avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    with_image = sum(1 for r in reviews if r.get("image_count", 0) > 0)
    anonymous_count = sum(1 for r in reviews if r.get("is_anonymous", False))
    reply_count_total = sum(r.get("reply_count", 0) for r in reviews)

    summary = {
        "total": total,
        "avg_score": avg_score,
        "score_distribution": score_distribution,
        "with_image": with_image,
        "anonymous_count": anonymous_count,
        "reply_count_total": reply_count_total,
    }
    logger.info("Summary: %s", summary)
    return summary
