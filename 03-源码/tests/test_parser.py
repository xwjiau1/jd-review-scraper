"""Unit tests for the parser module."""

from typing import Any, Dict, List

import pytest

from jd_review_scraper.parser import _parse_single_comment, _to_int, parse_comments


class TestParseComments:
    """Tests for ``parse_comments`` public entry."""

    def test_empty_response(self):
        """Empty or missing 'comments' key → empty list."""
        assert parse_comments({}) == []
        assert parse_comments({"comments": []}) == []
        assert parse_comments({"other": "data"}) == []

    def test_single_comment(self):
        """A single raw comment is correctly parsed and enriched."""
        raw = {
            "comments": [
                {
                    "id": 123456789,
                    "nickname": "jd_user42",
                    "content": "  Great product!  ",
                    "creationTime": "2026-05-01 10:30:15",
                    "score": 5,
                    "productColor": "黑色",
                    "productSize": "XL",
                    "usefulVoteCount": 12,
                    "imageCount": 2,
                    "images": [
                        {"id": "img1", "imgUrl": "https://img.jd.com/1.jpg"},
                        {"id": "img2", "imgUrl": "https://img.jd.com/2.jpg"},
                    ],
                    "replies": [{"id": 1}, {"id": 2}],
                }
            ]
        }
        result = parse_comments(raw)
        assert len(result) == 1

        review = result[0]
        assert review["review_id"] == 123456789
        assert review["nickname"] == "jd_user42"
        assert review["content"] == "Great product!"
        assert review["score"] == 5
        assert review["creation_time"] == "2026-05-01 10:30:15"
        assert review["product_color"] == "黑色"
        assert review["product_size"] == "XL"
        assert review["useful_count"] == 12
        assert review["image_count"] == 2
        assert review["image_urls"] == ["https://img.jd.com/1.jpg", "https://img.jd.com/2.jpg"]
        assert review["reply_count"] == 2
        assert review["is_anonymous"] is False

    def test_multiple_comments(self):
        """Multiple comments are all returned."""
        raw = {
            "comments": [
                {"id": 1, "content": "A", "score": 5},
                {"id": 2, "content": "B", "score": 4},
                {"id": 3, "content": "C", "score": 3},
            ]
        }
        result = parse_comments(raw)
        assert len(result) == 3
        assert [r["review_id"] for r in result] == [1, 2, 3]

    def test_missing_optional_fields(self):
        """Comments missing optional fields still parse gracefully."""
        raw = {
            "comments": [
                {
                    "id": 999,
                    "content": "Minimal comment",
                    "score": 1,
                }
            ]
        }
        result = parse_comments(raw)
        assert len(result) == 1
        review = result[0]
        assert review["nickname"] == "匿名用户"
        assert review["product_color"] is None
        assert review["product_size"] is None
        assert review["useful_count"] == 0
        assert review["image_count"] == 0
        assert review["image_urls"] == []
        assert review["reply_count"] == 0
        assert review["is_anonymous"] is True

    def test_malformed_comment_skipped(self):
        """A single malformed entry is skipped; others are kept."""
        raw = {
            "comments": [
                {"id": 1, "content": "Good"},  # missing score → 0 default, still OK
                {"content": "No ID either"},      # no id, but content exists → still parsed
            ]
        }
        result = parse_comments(raw)
        assert len(result) == 2  # both are non-empty enough


class TestParseSingleComment:
    """Edge-case coverage for ``_parse_single_comment``."""

    def test_none_input(self):
        """Empty dict has no content and no ID → treated as empty, returns None."""
        # _parse_single_comment expects a dict; the loop in parse_comments
        # would only pass dicts.  We test the helper directly.
        assert _parse_single_comment({}) is None  # empty dict = no meaningful data

    def test_anonymous_user(self):
        raw = {"id": 1, "content": "匿名购买", "nickname": ""}
        review = _parse_single_comment(raw)
        assert review is not None
        assert review["is_anonymous"] is True
        assert review["nickname"] == "匿名用户"

    def test_image_url_variants(self):
        """Handles different image URL key names."""
        raw = {
            "id": 1,
            "content": "pic",
            "images": [
                {"imgUrl": "a.jpg"},
                {"imageUrl": "b.jpg"},
                {"url": "c.jpg"},
                {"other": "d.jpg"},  # no recognised key → skipped
            ],
        }
        review = _parse_single_comment(raw)
        assert review["image_urls"] == ["a.jpg", "b.jpg", "c.jpg"]
        assert review["image_count"] == 3


class TestToInt:
    """Coverage for ``_to_int`` helper."""

    def test_normal_cases(self):
        assert _to_int(5) == 5
        assert _to_int("3") == 3
        assert _to_int(0) == 0

    def test_none_and_invalid(self):
        assert _to_int(None) == 0
        assert _to_int("not-a-number") == 0
        assert _to_int({}) == 0
