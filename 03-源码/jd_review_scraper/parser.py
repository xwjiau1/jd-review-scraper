"""Parser for JD comment API JSON responses."""

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def parse_comments(api_response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Parse JD comment API response into a flat list of review dicts.

    Extracted fields:
      - product_id      (str)
      - review_id       (int)
      - nickname        (str)
      - content         (str, stripped)
      - score           (int, 1–5)
      - creation_time   (str)
      - product_color   (Optional[str])
      - product_size    (Optional[str])
      - useful_count    (int)
      - image_count     (int)
      - image_urls      (List[str])
      - reply_count     (int)
      - is_anonymous    (bool)

    Args:
        api_response: Raw JSON dict from JD comment API.

    Returns:
        List of cleaned review dictionaries. Empty list if no comments.
    """
    comments: List[Dict[str, Any]] = api_response.get("comments", [])
    if not comments:
        logger.debug("No 'comments' key or empty list in API response.")
        return []

    result: List[Dict[str, Any]] = []
    for raw in comments:
        try:
            parsed = _parse_single_comment(raw)
            if parsed:
                result.append(parsed)
        except Exception as exc:
            logger.warning("Failed to parse comment entry: %s — skipping.", exc)
            continue

    logger.info("Parsed %d comments from API response.", len(result))
    return result


def _parse_single_comment(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Transform a single raw comment entry into a cleaned dict.

    Returns ``None`` if the entry is effectively empty (no content, no ID).
    """
    review_id = raw.get("id")
    content = (raw.get("content") or "").strip()

    # Skip entries that have neither ID nor meaningful content
    if review_id is None and not content:
        return None

    # Image URLs extraction
    images = raw.get("images", [])
    image_urls: List[str] = []
    if isinstance(images, list):
        for img in images:
            if isinstance(img, dict):
                url = img.get("imgUrl") or img.get("imageUrl") or img.get("url")
                if url:
                    image_urls.append(str(url))

    # Reply count
    replies = raw.get("replies", [])
    reply_count = len(replies) if isinstance(replies, list) else 0

    # Nickname handling (anonymous users may lack nickname)
    nickname = raw.get("nickname") or ""
    is_anonymous = not bool(nickname.strip())

    return {
        "product_id": str(raw.get("productId", "")),
        "review_id": review_id,
        "nickname": nickname.strip() if nickname else "匿名用户",
        "content": content,
        "score": _to_int(raw.get("score")),
        "creation_time": raw.get("creationTime") or raw.get("createTime") or "",
        "product_color": raw.get("productColor") or None,
        "product_size": raw.get("productSize") or None,
        "useful_count": _to_int(raw.get("usefulVoteCount"), 0),
        "image_count": len(image_urls),
        "image_urls": image_urls,
        "reply_count": reply_count,
        "is_anonymous": is_anonymous,
    }


def _to_int(value: Any, default: int = 0) -> int:
    """Safely coerce ``value`` to ``int``."""
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default
