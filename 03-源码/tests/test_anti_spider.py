"""Unit tests for the anti_spider module (mocked requests)."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from jd_review_scraper.anti_spider import AntiSpider


class TestAntiSpiderRequest:
    """Tests for ``AntiSpider.request()`` with mocked network."""

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_successful_request(self, mock_sleep):
        """A 200 response is returned immediately."""
        session = MagicMock(spec=requests.Session)
        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.raise_for_status.return_value = None
        session.get.return_value = fake_response

        anti = AntiSpider(session=session)
        result = anti.request("https://example.com")

        assert result is fake_response
        assert session.get.call_count == 1

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_429_then_success(self, mock_sleep):
        """429 triggers one retry with slowdown, then succeeds."""
        session = MagicMock(spec=requests.Session)
        bad = MagicMock()
        bad.status_code = 429
        good = MagicMock()
        good.status_code = 200
        good.raise_for_status.return_value = None

        session.get.side_effect = [bad, good]

        anti = AntiSpider(session=session)
        result = anti.request("https://example.com")

        assert result is good
        assert session.get.call_count == 2
        # sleep called at least once for the slowdown
        assert mock_sleep.call_count >= 1

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_500_then_success(self, mock_sleep):
        """500 with retry and backoff, then succeeds."""
        session = MagicMock(spec=requests.Session)
        bad = MagicMock()
        bad.status_code = 500
        bad.raise_for_status.side_effect = requests.exceptions.HTTPError("500")
        good = MagicMock()
        good.status_code = 200
        good.raise_for_status.return_value = None

        session.get.side_effect = [bad, good]

        anti = AntiSpider(session=session)
        result = anti.request("https://example.com")

        assert result is good
        assert session.get.call_count == 2

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_all_retries_exhausted(self, mock_sleep):
        """All retries fail → raises RequestException."""
        session = MagicMock(spec=requests.Session)
        bad = MagicMock()
        bad.status_code = 500
        bad.raise_for_status.side_effect = requests.exceptions.HTTPError("500")

        session.get.side_effect = [bad, bad, bad]

        anti = AntiSpider(session=session)
        with pytest.raises(requests.exceptions.RequestException):
            anti.request("https://example.com")

        assert session.get.call_count == 3  # max_retries default

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_connection_error_retry(self, mock_sleep):
        """ConnectionError triggers retry via exception path."""
        session = MagicMock(spec=requests.Session)
        session.get.side_effect = [
            requests.exceptions.ConnectionError("refused"),
            requests.exceptions.ConnectionError("refused"),
            requests.exceptions.ConnectionError("refused"),
        ]

        anti = AntiSpider(session=session)
        with pytest.raises(requests.exceptions.RequestException):
            anti.request("https://example.com")

        assert session.get.call_count == 3

    @patch("jd_review_scraper.anti_spider.time.sleep", return_value=None)
    def test_headers_contain_ua_and_referer(self, mock_sleep):
        """Every request carries User-Agent and Referer headers."""
        session = MagicMock(spec=requests.Session)
        fake_response = MagicMock()
        fake_response.status_code = 200
        fake_response.raise_for_status.return_value = None
        session.get.return_value = fake_response

        anti = AntiSpider(session=session)
        anti.request("https://example.com")

        _, kwargs = session.get.call_args
        headers = kwargs["headers"]
        assert "User-Agent" in headers
        assert "Referer" in headers
        assert headers["Referer"] == "https://item.jd.com/"
