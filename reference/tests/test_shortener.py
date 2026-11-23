import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from shortener.app import create_app


class ShortenerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "links.sqlite3"

    def test_creation_and_redirect_after_restart(self):
        destination = "https://example.org/page?q=1"
        with TestClient(create_app(self.db)) as client:
            response = client.post("/api/links", json={"url": destination})
            self.assertEqual(response.status_code, 201)
            link = response.json()
            self.assertEqual(link["path"], f"/r/{link['code']}")
        with TestClient(create_app(self.db), follow_redirects=False) as client:
            redirect = client.get(link["path"])
            self.assertEqual(redirect.status_code, 302)
            self.assertEqual(redirect.headers["location"], destination)

    def test_unknown_code(self):
        with TestClient(create_app(self.db)) as client:
            self.assertEqual(client.get("/r/missing").status_code, 404)

    def test_invalid_urls(self):
        with TestClient(create_app(self.db)) as client:
            for url in ("not a URL", "javascript:alert(1)", "ftp://example.org"):
                with self.subTest(url=url):
                    self.assertEqual(client.post("/api/links", json={"url": url}).status_code, 422)

    def test_homepage(self):
        with TestClient(create_app(self.db)) as client:
            response = client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Destination URL", response.text)
