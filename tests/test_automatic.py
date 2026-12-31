import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forgepad import Client
from forgepad.detection import Finding

BAD = "def add(a, b):\n    return a - b\n"
GOOD = BAD.replace(" - ", " + ")
FOUND = Finding("calc.py", "add", 1, 1, 0, False)


class Automatic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        (self.root / "tests").mkdir(parents=True)
        self.src = self.root / "calc.py"
        self.src.write_bytes(BAD.encode())
        (self.root / "api.py").write_text("from calc import add\n")
        self.test = self.root / "tests/test_api.py"
        self.test.write_text("""import unittest
from api import add
class T(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(add(4, 3), 7)
""")
        self.client = Client(self.root, state=self.root.parent / "state")
        self.addCleanup(self.client.close)

    def auto(self, review=lambda target: target == FOUND, runs=4):
        return self.client.auto_debug("Correct addition", approve_target=review,
            approve_wasi=lambda root, count: root == self.root.resolve() and count == runs)

    def test_budget(self):
        with patch.object(self.client, "detect") as detect:
            with self.assertRaises(PermissionError):
                self.auto(runs=3)
            detect.assert_not_called()

    def test_no_failure(self):
        with patch.object(self.client, "detect", return_value=(None, ())):
            self.assertIsNone(self.auto(lambda target: self.fail()))

    def test_refuse_missing_and_ambiguous(self):
        for findings in [(), (Finding("calc.py", "add", 2, 1, 0, False),)]:
            with patch.object(self.client, "detect", return_value=("failure", findings)):
                with self.assertRaises(ValueError):
                    self.auto(lambda target: self.fail())

    def test_decline_or_stale(self):
        def change(target):
            self.test.write_text("changed")
            return True
        with patch.object(self.client, "detect", return_value=("failure", (FOUND,))), \
                patch.object(self.client._route, "generate") as generate:
            with self.assertRaises(PermissionError):
                self.auto(lambda target: 1)
            with self.assertRaises(ValueError):
                self.auto(change)
            generate.assert_not_called()

    @unittest.skipUnless(os.getenv("FORGEPAD_LIVE_WASI") == "1", "needs WASI")
    def test_across_files(self):
        with patch.object(self.client._route, "generate", return_value=(GOOD, 6)):
            proposal = self.auto()
            self.assertEqual(proposal.after, GOOD)
            self.assertEqual(self.src.read_text(), BAD)
            self.test.write_text("changed")
            with self.assertRaises(ValueError):
                self.client.apply(proposal, approve=lambda p: True)
            self.assertEqual(self.src.read_text(), BAD)
