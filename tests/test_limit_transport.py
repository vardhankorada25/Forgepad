"""Local HTTP fixture for retry behavior. No keys or project content."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import unittest
from urllib.error import HTTPError

from forgepad.provider import Provider


class LimitTransport(unittest.TestCase):
    def setUp(self):
        self.statuses = []
        self.requests = []
        statuses, requests = self.statuses, self.requests

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                requests.append((self.path, self.headers.get("Authorization")))
                status, wait = statuses.pop(0)
                self.send_response(status)
                if wait:
                    self.send_header("Retry-After", wait)
                self.send_header("X-RateLimit-Remaining", "1" if status == 200 else "0")
                self.end_headers()
                self.wfile.write(b'{"data":[{"id":"fixture"}]}')

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.provider = Provider(f"http://127.0.0.1:{server.server_port}/v1")

    def test_recovers_and_refreshes_headers(self):
        self.statuses.extend([(429, "1"), (200, None)])
        self.assertEqual(self.provider.models(), ["fixture"])
        self.assertEqual(self.requests, [("/v1/models", None)] * 2)
        self.assertEqual(self.provider.rate, {"X-RateLimit-Remaining": "1"})

    def test_repeated_throttle_stops(self):
        self.statuses.extend([(429, "1"), (429, "2")])
        with self.assertRaises(HTTPError) as raised:
            self.provider.models()
        self.assertEqual(raised.exception.code, 429)
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(self.provider.rate["Retry-After"], "2")

    def test_excessive_delay_is_not_retried(self):
        self.statuses.append((429, "600"))
        with self.assertRaises(HTTPError):
            self.provider.models()
        self.assertEqual(len(self.requests), 1)
