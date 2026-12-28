"""The public film comes from the same file as the submission."""

import http.client
import unittest
from unittest import mock

from home import server
from tests import test_phase3


class Film(unittest.TestCase):
    def setUp(self):
        site = test_phase3.Website()
        self.addCleanup(site.doCleanups)
        site.setUp()
        self.port = site.server.server_port
        self.ask = site.ask
        self.movie = server.FILM.read_bytes()

    def get(self, byte_range=None, method="GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(conn.close)
        conn.request(method, "/demo.mp4", headers={"Range": byte_range} if byte_range else {})
        res = conn.getresponse()
        return res, res.read()

    def test_one_file_and_no_other_docs(self):
        page, html = self.ask("GET", "/")
        self.assertIn("media-src 'self'", page.getheader("Content-Security-Policy"))
        self.assertIn('href="/demo.mp4"', html)
        self.assertNotIn('src="/demo.mp4"', html)
        for other in ("/docs/phase13/demo.mp4", "/docs/phase13/runs.json", "/runs.json"):
            self.assertEqual(self.ask("GET", other)[0].status, 404)
        head, empty = self.get(method="HEAD")
        self.assertEqual((head.status, head.getheader("Content-Length"), empty), (200, str(len(self.movie)), b""))
        res, data = self.get()
        self.assertEqual(res.getheader("Content-Type"), "video/mp4")
        self.assertEqual(res.getheader("Accept-Ranges"), "bytes")
        self.assertEqual((res.status, data == self.movie), (200, True))
        with mock.patch.object(server, "FILM", server.FILM.with_name("missing.mp4")):
            self.assertEqual(self.get()[0].status, 404)

    def test_seeking_at_both_ends(self):
        n = len(self.movie)
        for spec, first, end in (("0-1", 0, 2), ("24-65590", 24, 65591), (f"{n-5}-", n-5, n),
                                 ("-19", n-19, n), (f"{n-3}-{n+3}", n-3, n)):
            with self.subTest(spec):
                res, data = self.get("bytes=" + spec)
                self.assertEqual(res.status, 206)
                self.assertEqual(res.getheader("Content-Range"), f"bytes {first}-{end-1}/{n}")
                self.assertEqual(res.getheader("Content-Length"), str(end-first))
                self.assertEqual(data, self.movie[first:end])
        for spec in (f"{n}-", "19-2", "-0"):
            res, data = self.get("bytes=" + spec)
            self.assertEqual((res.status, res.getheader("Content-Range"), data), (416, f"bytes */{n}", b""))
