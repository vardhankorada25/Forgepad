import unittest
from unittest.mock import patch

from forgepad.focus import assertion_summary
from forgepad.wasi import run_snapshot


class WorkersAndEvidence(unittest.TestCase):
    def test_single_failure(self):
        issue = ("FAIL: test_sum\nTraceback (most recent call last):\n"
                 "  line 22\nAssertionError: 2 != 4\n- 2\n+ 4\n\n---\nFAILED")
        self.assertEqual(assertion_summary(issue), "AssertionError: 2 != 4\n- 2\n+ 4")
        for other in (issue + "\n" + issue, issue.replace("FAIL:", "FAILED:"),
                      issue.replace("AssertionError:", "ValueError:"),
                      issue.replace("2 != 4", "x" * 700), "AssertionError: x"):
            self.assertEqual(assertion_summary(other), other)

    def test_native_crash_never_accepts_marker(self):
        with patch("forgepad.wasi.unpack"), patch("forgepad.wasi.subprocess.Popen") as popen:
            child = popen.return_value.__enter__.return_value
            child.communicate.return_value = (b"FORGEPAD_CHECKS 5 0", b"")
            child.returncode = -11
            with self.assertRaisesRegex(RuntimeError, "Exit -11.*Profile js"):
                run_snapshot({"main.js": ""}, 5, script="js")
            popen.assert_called_once()
