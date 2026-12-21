import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import Mock, patch
from forgepad.core import Project, clean
from forgepad.provider import Provider
from forgepad.__main__ import check


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.gettempdir()) / uuid.uuid4().hex
        self.temp.mkdir()
        self.addCleanup(shutil.rmtree, self.temp)
        self.root = self.temp / "repo"
        self.root.mkdir()
        self.p = Project(self.root, self.temp / "state")
        self.addCleanup(self.p.db.close)

    def test_paths(self):
        for name in ("../outside", "/file", "C:\\file", ".git/config", ".env.local",
                     "NUL.py", "id_rsa", "abc:ads", "folder/../file", "a.", "file.pem"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.p.path(name)

    def test_external_link(self):
        target = self.temp / "elsewhere"
        target.write_text("secret")
        os.link(target, self.root / "shared")
        with self.assertRaises(ValueError):
            self.p.read("shared")

    def test_stale_and_restore(self):
        self.p.save("lib/f.py", None, "first")
        with self.assertRaises(ValueError):
            self.p.save("lib/f.py", "old", "bad")
        self.p.save("lib/f.py", "first", "second")
        self.p.save("lib/f.py", *self.p.undo_pair("lib/f.py"))
        self.assertEqual(self.p.read("lib/f.py"), "first")

    def test_git(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root/".gitignore").write_text("hidden.py\n")
        (self.root/"hidden.py").touch()
        (self.root/"ok.py").write_text("def hello(): pass")
        self.assertEqual(list(self.p.outline()), [".gitignore", "ok.py  hello"])

    def test_secret(self):
        self.assertEqual(clean("api_key=abcdefghijk"), "[redacted]")
        (self.root/"settings.py").write_text("password='example-pass'")
        client = Mock()
        with self.assertRaises(ValueError):
            self.p.ask(client, "local", "read", "settings.py")
        client.generate.assert_not_called()

    def test_remote_does_not_include_history(self):
        self.p.log("user", "private phrase")
        client = Mock(remote=True)
        client.generate.return_value = ("ok", 8)
        self.p.ask(client, "remote", "hello")
        self.assertNotIn("private phrase", str(client.generate.call_args))

    def test_malformed_proposal(self):
        client = Mock()
        client.generate.return_value = ("I have edited it", 3)
        with self.assertRaises(ValueError):
            self.p.ask(client, "model", "write", "x.py", True)
        self.assertIsNone(self.p.read("x.py"))

    def test_command_denied(self):
        with patch("builtins.input", return_value="no"), patch("subprocess.run") as run:
            self.assertIsNone(check(self.p, ["python"]))
            run.assert_not_called()

    def test_command_approved(self):
        with patch("builtins.input", return_value="yes"):
            self.assertEqual(check(self.p, [sys.executable, "-c", "print(12)"]), (0, "12\n"))

    def test_local_boundary(self):
        for url in ("https://example.org", "http://127.0.0.1.example.com",
                    "http://127.0.0.1@evil.invalid", "http://localhost:8000"):
            with self.assertRaises(ValueError):
                Provider(url)
        with self.assertRaises(ValueError):
            Provider("http://example.org", True)

    def test_compatible_http_and_retry(self):
        calls = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), body["model"]))
                if len(calls) == 1:
                    self.send_response(429)
                    self.send_header("Retry-After", "2")
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}],"usage":{"total_tokens":7}}')

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = Provider(f"http://127.0.0.1:{server.server_port}/v1")
                with patch("time.sleep") as sleep, patch.dict(os.environ, FORGEPAD_KEY="test"):
                    self.assertEqual(client.generate("m", []), ("ok", 7))
                    sleep.assert_called_once_with(2)
                self.assertEqual(calls, [("/v1/chat/completions", None, "m")] * 2)
            finally:
                server.shutdown()
                thread.join()
