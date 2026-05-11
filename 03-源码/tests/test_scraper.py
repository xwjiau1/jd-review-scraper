"""Integration tests for the scraper module (fully mocked network)."""

from unittest.mock import MagicMock, patch

import pytest

from jd_review_scraper.scraper import ReviewScraper


class TestReviewScraperScrapeProduct:
    """Tests for ``ReviewScraper.scrape_product`` with mocked API responses."""

    def _make_response(self, comments: list, status_code: int = 200) -> MagicMock:
        """Helper to build a mock response object."""
        resp = MagicMock()
        resp.status_code = status_code
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"comments": comments}
        return resp

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    @patch("jd_review_scraper.scraper.AntiSpider.request")
    def test_single_page_single_comment(self, mock_request, mock_sleep):
        """One page with one comment, next page empty → returns exactly that comment."""
        page0 = self._make_response(
            [
                {
                    "id": 111,
                    "nickname": "user_a",
                    "content": "Nice",
                    "score": 5,
                    "creationTime": "2026-05-01 10:00:00",
                    "productColor": "红",
                    "productSize": "M",
                    "usefulVoteCount": 3,
                    "imageCount": 0,
                    "images": [],
                    "replies": [],
                }
            ]
        )
        page1 = self._make_response([])  # triggers termination
        mock_request.side_effect = [page0, page1]

        scraper = ReviewScraper()
        reviews = scraper.scrape_product("100001", max_pages=5)

        assert len(reviews) == 1
        assert reviews[0]["review_id"] == 111
        assert reviews[0]["product_id"] == "100001"
        assert mock_request.call_count == 2  # page 0 + page 1 (empty break)

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    @patch("jd_review_scraper.scraper.AntiSpider.request")
    def test_multi_page_then_empty(self, mock_request, mock_sleep):
        """Pages 0,1 have data; page 2 is empty → stops automatically."""
        page0 = self._make_response([{"id": 1, "content": "A", "score": 5}])
        page1 = self._make_response([{"id": 2, "content": "B", "score": 4}])
        page2 = self._make_response([])  # no more data

        mock_request.side_effect = [page0, page1, page2]

        scraper = ReviewScraper()
        reviews = scraper.scrape_product("100002", max_pages=10)

        assert len(reviews) == 2
        assert [r["review_id"] for r in reviews] == [1, 2]
        assert mock_request.call_count == 3

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    @patch("jd_review_scraper.scraper.AntiSpider.request")
    def test_respects_max_pages(self, mock_request, mock_sleep):
        """Even if data keeps coming, stops at max_pages."""
        pages = [self._make_response([{"id": i, "content": f"C{i}", "score": 5}]) for i in range(5)]
        mock_request.side_effect = pages

        scraper = ReviewScraper()
        reviews = scraper.scrape_product("100003", max_pages=3)

        assert len(reviews) == 3
        assert mock_request.call_count == 3

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    @patch("jd_review_scraper.scraper.AntiSpider.request")
    def test_json_parse_failure_breaks(self, mock_request, mock_sleep):
        """If a page fails to decode, scraping halts for that product."""
        good = self._make_response([{"id": 1, "content": "OK", "score": 5}])
        bad = MagicMock()
        bad.json.side_effect = ValueError("corrupt json")
        bad.status_code = 200
        bad.raise_for_status.return_value = None

        mock_request.side_effect = [good, bad]

        scraper = ReviewScraper()
        reviews = scraper.scrape_product("100004", max_pages=10)

        assert len(reviews) == 1
        assert reviews[0]["content"] == "OK"
        assert mock_request.call_count == 2

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    @patch("jd_review_scraper.scraper.AntiSpider.request")
    def test_review_type_filter_in_url(self, mock_request, mock_sleep):
        """Different review_type yields different score parameter in URL."""
        mock_request.return_value = self._make_response([])

        scraper = ReviewScraper()
        scraper.scrape_product("100005", max_pages=1, review_type="bad")

        called_url = mock_request.call_args[0][0]
        assert "score=1" in called_url


class TestReviewScraperScrapeShop:
    """Tests for the shop-level stub."""

    @patch("jd_review_scraper.scraper.get_shop_products")
    def test_stub_returns_empty(self, mock_get_products):
        """MVP shop mode returns empty list."""
        mock_get_products.return_value = []

        scraper = ReviewScraper()
        reviews = scraper.scrape_shop("shop_123")

        assert reviews == []
        mock_get_products.assert_called_once_with("shop_123")
