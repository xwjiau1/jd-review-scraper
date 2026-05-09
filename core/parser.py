#!/usr/bin/env python3
"""
core/parser.py - JSON 解析 + 字段映射
将 JD 接口返回的原始 JSON 映射为与 comments 表结构完全一致的字典。
"""
import logging
from typing import List, Dict, Any, Optional

from utils.time_parser import parse_time, extract_date_parts

logger = logging.getLogger(__name__)


def parse_page(data: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not data or not isinstance(data, dict):
        return []
    comments = data.get("comments", [])
    if not comments:
        return []
    result = []
    for c in comments:
        try:
            parsed = _map_single(c)
            if parsed:
                result.append(parsed)
        except Exception as e:
            logger.warning(f"单条解析失败: {e}")
    return result


def _map_single(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    comment_id = str(raw.get("id", ""))
    if not comment_id:
        return None

    content = raw.get("content", "").strip()
    score = _to_int(raw.get("score"), default=5)

    user_id = raw.get("userId", "") or raw.get("userClientShow", "")
    user_nickname = raw.get("nickname", "")
    user_level = raw.get("userLevelName", "")

    useful_vote = _to_int(raw.get("usefulVoteCount"), default=0)
    reply_count = _to_int(raw.get("replyCount"), default=0)

    images = raw.get("images", [])
    image_count = len(images)
    has_image = 1 if image_count > 0 else 0
    has_video = 1 if raw.get("videoStatus") or raw.get("imageStatus") == 2 else 0

    product_color = raw.get("productColor", "")
    product_size = raw.get("productSize", "")

    raw_time = raw.get("creationTime") or raw.get("created")
    comment_time = parse_time(raw_time)
    date_parts = extract_date_parts(comment_time)

    return {
        "comment_id": comment_id,
        "user_id": user_id,
        "user_nickname": user_nickname,
        "user_level": user_level,
        "score": score,
        "content": content,
        "content_length": len(content),
        "has_image": has_image,
        "image_count": image_count,
        "has_video": has_video,
        "useful_vote": useful_vote,
        "reply_count": reply_count,
        "product_color": product_color,
        "product_size": product_size,
        "comment_time": comment_time,
        "comment_date": date_parts["comment_date"],
        "comment_year": date_parts["comment_year"],
        "comment_month": date_parts["comment_month"],
        "comment_week": date_parts["comment_week"],
    }


def parse_product_summary(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not data or not isinstance(data, dict):
        return {}
    summary = data.get("productCommentSummary", {})
    return {
        "product_id": str(summary.get("productId", "")),
        "comment_count": _to_int(summary.get("commentCountStr"), default=0),
        "good_count": _to_int(summary.get("goodCountStr"), default=0),
        "general_count": _to_int(summary.get("generalCountStr"), default=0),
        "poor_count": _to_int(summary.get("poorCountStr"), default=0),
        "good_rate": summary.get("goodRateShow", 0.0),
    }


def _to_int(val, default: int = 0) -> int:
    if val is None:
        return default
    try:
        return int(val)
    except (ValueError, TypeError):
        return default
