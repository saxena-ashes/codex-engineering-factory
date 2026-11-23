import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from shortener.app import create_app


class RedirectNotFoundTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "links.sqlite3"

    def test_missing_code_returns_plain_text(self):
        with TestClient(create_app(self.db), follow_redirects=False) as client:
            response = client.get("/r/missing")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.headers["content-type"].split(";", 1)[0], "text/plain")
        self.assertEqual(response.content, b"Not Found")

    def test_unmatched_route_retains_framework_response(self):
        with TestClient(create_app(self.db), follow_redirects=False) as client:
            response = client.get("/unmatched")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.headers["content-type"].split(";", 1)[0], "application/json")
        self.assertEqual(response.json(), {"detail": "Not Found"})
