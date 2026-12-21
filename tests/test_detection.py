import json
import os
import unittest
from unittest.mock import Mock, patch

from forgepad import Client
from forgepad.detection import detect, validated
from forgepad.wasi import run_snapshot


class DetectionTests(unittest.TestCase):
    def setUp(self):
        self.files = {"lib.py": "def calc(x): return x\n",
                      "tests/test_a.py": "def test_wrong(): pass\n"}
        self.row = ["lib.py", 1, "calc", 2, 1, 0]

    def test_snapshot_membership_and_source_coordinates(self):
        rows = [self.row, ["tests/test_a.py", 1, "test_wrong", 1, 0, 0]]
        for i, value in enumerate(["../lib.py", 2, "missing", True, -1, 3]):
            bad = self.row.copy()
            bad[i] = value
            rows.append(bad)
        hit, = validated(self.files, json.dumps(rows))
        self.assertEqual((hit.path, hit.symbol, hit.failures, hit.passes), ("lib.py", "calc", 2, 1))

    def test_bounded_evidence(self):
        for invalid in ["{}", " " * 3501, json.dumps([self.row] * 33)]:
            self.assertRaises(ValueError, validated, self.files, invalid)

    @patch("forgepad.detection.run_snapshot")
    def test_approval_before_scan(self, run):
        client = Mock()
        for decision in (None, False, 1):
            with self.assertRaises(PermissionError):
                Client.detect(client, approve_wasi=lambda *_: decision)
        run.assert_not_called()

    @patch("forgepad.detection.run_snapshot", return_value=None)
    def test_snapshot_change(self, run):
        with patch("forgepad.detection.collect", side_effect=[self.files, {}]):
            self.assertRaisesRegex(ValueError, "changed", detect, Mock())

    @patch("forgepad.detection.run_snapshot", return_value="ImportError")
    def test_unlocalized_failure(self, run):
        with patch("forgepad.detection.collect", return_value=self.files):
            self.assertEqual(detect(Mock()), ("ImportError", ()))

    @unittest.skipUnless(os.getenv("FORGEPAD_LIVE_WASI") == "1", "requires Python WASI")
    def test_passing_coverage_demotes_shared_wrapper(self):
        files = {
            "entry.py": "from lib import calc\ndef api(x): return calc(x) if x else 0",
            "lib.py": "def calc(x): return x - 1",
            "tests/test_calls.py": """import unittest
from entry import api
class Checks(unittest.TestCase):
    def test_pass(self): self.assertEqual(api(0), 0)
    def test_fail(self): self.assertEqual(api(2), 3)
"""}
        evidence = []
        issue = run_snapshot(files, 60, trace=evidence.append)
        self.assertIn("AssertionError", issue)
        self.assertNotIn("FORGEPAD_TRACE", issue)
        hits = validated(files, evidence[0])
        self.assertEqual([(h.symbol, h.passes) for h in hits], [("calc", 0), ("api", 1)])
