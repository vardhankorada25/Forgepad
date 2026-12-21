"""Local readiness and fresh benchmark contracts."""
import contextlib
import io
import unittest
from unittest.mock import patch

from forgepad.__main__ import main, offline_status
import fresh_check


class StatusTests(unittest.TestCase):
    def test_no_project_or_generation(self):
        with patch("sys.argv", ["forgepad", "offline-status", "--profile", "cases"]), \
                patch("forgepad.__main__.Project") as project, \
                patch("forgepad.__main__.Provider") as provider, \
                patch("forgepad.wasi.verified_archive") as read, contextlib.redirect_stdout(io.StringIO()):
            provider.return_value.models.return_value = ["qwen2.5-coder:1.5b"]
            self.assertEqual(main(), 0)
            provider.assert_called_once_with(retries=0)
            provider.return_value.generate.assert_not_called()
            project.assert_not_called()
            read.assert_not_called()

    def test_reject_routes_before_contact(self):
        for option in (["--base", "https://example.invalid"], ["--remote"], ["--vault"]):
            with patch("sys.argv", ["forgepad", *option, "offline-status"]), \
                    patch("forgepad.__main__.Provider") as provider, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main()
                self.assertEqual(error.exception.code, 2)
                provider.assert_not_called()

    def test_reports_all_missing_dependencies(self):
        with patch("forgepad.provider.Provider.models", side_effect=OSError("private data")), \
                patch("forgepad.wasi.engine_package", return_value=("url","hash")), \
                patch("forgepad.wasi.verified_archive", side_effect=ValueError):
            report = offline_status("missing", "ts")
            self.assertFalse(report["ready"])
            self.assertNotIn("private data", str(report))
            self.assertEqual(report["missing_or_invalid"], ["rt.whl","qjs.wasm","ts.js"])

    def test_model_missing(self):
        with patch("forgepad.provider.Provider.models", return_value=[]):
            self.assertFalse(offline_status("absent", "cases")["ready"])


class BenchmarkTests(unittest.TestCase):
    def test_controls_before_either_model(self):
        cases = fresh_check.CASES
        self.assertEqual(len({case[0] for case in cases}), 6)
        events = []
        with patch("sys.argv", ["fresh_check.py", "--model", "a", "--model", "b"]), \
                patch.object(fresh_check.sys, "addaudithook"), patch("builtins.print"), \
                patch.object(fresh_check, "prepare", side_effect=lambda c, _: (c,"bad","good")), \
                patch.object(fresh_check, "run", side_effect=lambda *args: events.append("control")), \
                patch.object(fresh_check, "evaluate", side_effect=lambda c,b,m: events.append(m) or m=="b"):
            with self.assertRaises(SystemExit):
                fresh_check.main()
        self.assertEqual(events, ["control"]*6 + ["a"]*6 + ["b"]*6)
