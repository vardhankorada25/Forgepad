import tempfile
import shutil
import uuid
import unittest
from pathlib import Path
from unittest.mock import patch

from forgepad import Client


class LocalCap(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.gettempdir()) / uuid.uuid4().hex
        self.base.mkdir()
        self.addCleanup(shutil.rmtree, self.base)
        self.root = self.base / "app"
        self.root.mkdir()

    def client(self, **kwargs):
        return Client(self.root, state=self.base / "state", **kwargs)

    def test_reject_invalid_caps(self):
        for limit in (False, -1, 1.5, "3"):
            with self.assertRaises(ValueError):
                self.client(max_local_requests=limit)
        with self.assertRaises(ValueError):
            self.client(max_local_requests=1, base="https://example.org/v1",
                        approve_remote=lambda *args: True)

    @patch("forgepad.provider.Provider.generate", side_effect=TimeoutError)
    def test_failure_consumes_attempt(self, generate):
        with self.client(max_local_requests=1) as client:
            with self.assertRaises(TimeoutError):
                client.ask("Hello")
            self.assertEqual(client.local_requests_left, 0)
            with self.assertRaises(PermissionError):
                client.stream("Try again", lambda text: None)
            generate.assert_called_once()

    @patch("forgepad.provider.Provider.generate", return_value=("OK", 1))
    def test_default_unlimited_and_zero(self, generate):
        with self.client() as client:
            self.assertIsNone(client.local_requests_left)
            client.ask("Hello")
            client.ask("Again")
        with self.client(max_local_requests=0) as client:
            with self.assertRaises(PermissionError):
                client.ask("Disabled")
        self.assertEqual(generate.call_count, 2)
