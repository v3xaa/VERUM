import inspect
from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from . import analyzer
from .analyzer import analyze_url


CASES = [
    ("https://www.google.com", "low"),
    ("https://bit.ly/3abc", "medium"),
    ("http://192.168.0.1/login", "medium"),
    ("https://xn--pple-43d.com", "medium"),
    ("http://paypa1.com/login", "high"),
    ("https://secure-login.paypal.com.evil.top/verify", "high"),
]


class AnalyzerTests(SimpleTestCase):
    def test_required_cases(self):
        for url, level in CASES:
            with self.subTest(url=url):
                report = analyze_url(url)
                self.assertEqual(report["level"], level)
                self.assertLessEqual(report["score"], 100)
                self.assertGreaterEqual(report["score"], 0)

    def test_invalid_urls_raise(self):
        for url in ("", "notaurl", "ftp://example.com/file", "javascript:alert(1)"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    analyze_url(url)

    def test_analyzer_does_not_use_the_network(self):
        source = inspect.getsource(analyzer)
        self.assertNotIn("requests", source)
        self.assertNotIn("urlopen", source)
        self.assertNotIn("socket", source)
        analyze_url("https://www.google.com")


@override_settings(SAFE_BROWSING_API_KEY="")
class UrlCheckApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_google_is_low_and_skips_external_service(self):
        with patch("url_checker.external.requests.post") as post:
            response = self.client.post(
                "/api/url-check/",
                {"url": "https://www.google.com", "use_external": False},
                format="json",
                HTTP_SEC_FETCH_SITE="same-origin",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["level"], "low")
        self.assertEqual(response.data["external"]["status"], "skipped")
        self.assertEqual(
            response.data["disclaimer"],
            "Результат не є гарантією безпеки.",
        )
        post.assert_not_called()

    def test_rejects_empty_scheme_and_long_urls(self):
        for payload in (
            {"url": "  "},
            {"url": "ftp://example.com"},
            {"url": "https://example.com/" + ("a" * 2048)},
        ):
            with self.subTest(url=payload["url"][:40]):
                response = self.client.post(
                    "/api/url-check/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, 400)

    @override_settings(SAFE_BROWSING_API_KEY="test-key")
    def test_external_ok_unavailable_and_not_configured(self):
        with patch("url_checker.external.requests.post") as post:
            post.return_value.json.return_value = {"matches": [{"threatType": "MALWARE"}]}
            post.return_value.raise_for_status.return_value = None
            ok = self.client.post(
                "/api/url-check/",
                {"url": "https://example.com", "use_external": True},
                format="json",
            )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["external"]["status"], "ok")
        self.assertTrue(ok.data["external"]["flagged"])
        self.assertTrue(ok.data["external"]["used"])

        with patch(
            "url_checker.external.requests.post",
            side_effect=requests.ConnectionError("down"),
        ):
            down = self.client.post(
                "/api/url-check/",
                {"url": "https://example.com", "use_external": True},
                format="json",
            )
        self.assertEqual(down.data["external"]["status"], "unavailable")
        self.assertIsNone(down.data["external"]["flagged"])

        with override_settings(SAFE_BROWSING_API_KEY=""):
            with patch.dict("os.environ", {"SAFE_BROWSING_API_KEY": ""}, clear=False):
                with patch("url_checker.external.requests.post") as post:
                    missing = self.client.post(
                        "/api/url-check/",
                        {"url": "https://example.com", "use_external": True},
                        format="json",
                    )
        self.assertEqual(missing.data["external"]["status"], "not_configured")
        post.assert_not_called()

    def test_guest_throttle(self):
        last = None
        for _ in range(21):
            last = self.client.post(
                "/api/url-check/",
                {"url": "https://www.google.com"},
                format="json",
            )
        self.assertEqual(last.status_code, 429)
