import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from fastapi.testclient import TestClient

from shortener.app import create_app


class CustomAliasTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "links.sqlite3"
        self.destination = "https://example.org/page?q=1"

    def assert_redirect(self, client, path, destination):
        redirect = client.get(path, follow_redirects=False)
        self.assertEqual(redirect.status_code, 302)
        self.assertEqual(redirect.headers["location"], destination)

    def test_custom_alias_survives_restart(self):
        with TestClient(create_app(self.db)) as client:
            response = client.post("/api/links", json={"url": self.destination, "alias": "spring-sale"})
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json(), {"code": "spring-sale", "path": "/r/spring-sale"})
        with TestClient(create_app(self.db)) as client:
            self.assert_redirect(client, "/r/spring-sale", self.destination)

    def test_alias_boundaries_and_case_sensitivity(self):
        with TestClient(create_app(self.db)) as client:
            for alias in ("A", "a", "Z0-_" * 16):
                with self.subTest(alias=alias):
                    response = client.post("/api/links", json={"url": self.destination, "alias": alias})
                    self.assertEqual(response.status_code, 201)
                    self.assertEqual(response.json()["code"], alias)

    def test_invalid_aliases_leave_database_empty(self):
        invalid = ("", " ", "a b", "a\n", "a/b", "a?b", "a#b", "é", "a" * 65, None, 123, True, [], {})
        with TestClient(create_app(self.db)) as client:
            for alias in invalid:
                with self.subTest(alias=alias):
                    response = client.post("/api/links", json={"url": self.destination, "alias": alias})
                    self.assertEqual(response.status_code, 422)
                    self.assertTrue(
                        all(error["loc"][:2] == ["body", "alias"] for error in response.json()["detail"])
                    )
        with closing(sqlite3.connect(self.db)) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM links").fetchone(), (0,))

    def test_alias_cannot_replace_generated_code(self):
        with TestClient(create_app(self.db)) as client:
            with patch("shortener.app.secrets.token_urlsafe", return_value="generated_1"):
                created = client.post("/api/links", json={"url": self.destination})
            self.assertEqual(created.status_code, 201)
            duplicate = client.post("/api/links", json={"url": "https://example.net", "alias": "generated_1"})
            self.assertEqual(duplicate.status_code, 409)
            self.assertIn("alias", duplicate.json()["detail"].lower())
            self.assert_redirect(client, created.json()["path"], self.destination)

    def test_concurrent_requests_for_same_alias_have_one_winner(self):
        barrier = Barrier(2, timeout=5)
        destinations = (self.destination, "https://example.net/another")
        with TestClient(create_app(self.db)) as first, TestClient(create_app(self.db)) as second:
            def submit(client, destination):
                barrier.wait()
                response = client.post("/api/links", json={"url": destination, "alias": "shared"})
                return response.status_code, destination

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(submit, (first, second), destinations))
            self.assertCountEqual([status for status, _ in results], [201, 409])
            winner = next(destination for status, destination in results if status == 201)
            self.assert_redirect(first, "/r/shared", winner)
