#!/usr/bin/env python3
"""
core/classifier.py - 差评判定
"星级为主，语义为辅"
"""
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

BAD_KEYWORDS = [
    "质量差", "物流慢", "客服差", "与描述不符", "难用",
    "垃圾", "太差", "上当", "踩雷", "假货", "次品", "破裂",
    "漏液", "异味", "发霉", "生锈", "不工作", "无法使用",
    "坑", "忽悠", "失望",
]


def classify(score: int, content: str, enable_keyword: bool = False) -> Dict[str, any]:
    if score in (1, 2):
        return {"is_bad": 1, "bad_reason": "低星差评", "classification": "差评"}
    if score == 3:
        if enable_keyword and _has_bad_keyword(content):
            return {"is_bad": 1, "bad_reason": "中星+关键词命中", "classification": "中评→差评"}
        return {"is_bad": 0, "bad_reason": None, "classification": "中评"}
    if score in (4, 5):
        return {"is_bad": 0, "bad_reason": None, "classification": "好评"}
    if enable_keyword and _has_bad_keyword(content):
        return {"is_bad": 1, "bad_reason": "关键词命中", "classification": "差评"}
    return {"is_bad": 0, "bad_reason": None, "classification": "未知"}


def _has_bad_keyword(content: str) -> bool:
    if not content:
        return False
    for kw in BAD_KEYWORDS:
        if kw in content:
            return True
    return False


def add_keywords(new_keywords: List[str]) -> None:
    global BAD_KEYWORDS
    BAD_KEYWORDS = list(set(BAD_KEYWORDS + new_keywords))
    logger.info(f"关键词库已更新，当前共 {len(BAD_KEYWORDS)} 条")
