import unittest
from unittest.mock import Mock

from forgepad.focus import targeted_retry


class Predicates(unittest.TestCase):
    guards = ("def run(x, y, fallback):\r\n"
              "    if not x: x = fallback\r\n"
              "    if not y: y = fallback\r\n"
              "    return x, y\r\n")
    quotes = """def run(s):
    return s[0] in ("'", '"')
"""
    predicate = "def run(x):\n    if x:\n        return True\n"

    def edit(self, code, task, answer='"None"', tried=(), issue="AssertionError: wrong"):
        self.provider = Mock()
        self.provider.generate.return_value = answer, 6
        return targeted_retry(self.provider, "tiny", code, "run", task, issue, tried, initial=True)

    def test_guard_empty_pop(self):
        source = "def run(a):\n    items = sorted(a)\n    x = items.pop()\n    return {x: 1}\n"
        task = "Return an empty dictionary for no items"
        issue = "x = items.pop()\nIndexError: pop from empty list"
        patch, _, _ = self.edit(source, task, '"dict"', issue=issue)
        self.assertEqual(patch, source.replace("    x =", "    if not items:\n        return {}\n    x ="))
        for failure in [issue.replace("items", "other"), "IndexError: pop from empty list"]:
            self.assertIsNone(self.edit(source, task, issue=failure))
            self.provider.generate.assert_not_called()
        with self.assertRaisesRegex(ValueError, "declined"):
            self.edit(source, task, '"list"', issue=issue)

    def test_guard_integer_length(self):
        source = "def run(key):\n    if len(key) == 1:\n        return True\n"
        task = "Cache integer keys and single-character strings"
        issue = "if len(key) == 1:\nTypeError: object of type 'int' has no len()"
        patch, _, _ = self.edit(source, task, '"integer"', issue=issue)
        self.assertEqual(patch, source.replace("if len", "if isinstance(key, int) or len"))
        for other in [source.replace("run(key)", "run(key, int)"),
                      source.replace("== 1", "== 2"), source.replace("key", "value")]:
            self.assertIsNone(self.edit(other, task, issue=issue))
            self.provider.generate.assert_not_called()
        with self.assertRaisesRegex(ValueError, "declined"):
            self.edit(source, task, '"unknown"', issue=issue)

    def test_regex_newlines(self):
        source = 'import re\r\ndef run(s):\r\n    return re.match(r"(.*)", s)\r\n'
        task = "Keep newlines in the result"
        issue = r"AssertionError: 'a' != 'a\nb'"
        patch, cost, _ = self.edit(source, task, '"DOTALL"', issue=issue)
        self.assertEqual(patch, source.replace(', s)', ', s, re.DOTALL)'))
        self.assertEqual(cost, 6)
        for other in [source.replace("import re", ""), source.replace("run(s)", "run(s, re)"),
                      source.replace(", s)", ", s, re.I)"), source.replace(".*", "a*"),
                      source.replace(", s)", ", s,)"), source.replace("re.match", "lib.match")]:
            self.assertIsNone(self.edit(other, task, issue=issue))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(source, task, issue="AssertionError: wrong"))
        self.provider.generate.assert_not_called()

    def test_regex_prefix(self):
        source = 'import re\ndef run(s):\n    return re.search(r"[^\\\\][abc]", s) is not None\n'
        task = "Allow start of string unless preceded by backslash or underscore"
        issue = "AssertionError: False is not true"
        patch, _, _ = self.edit(source, task, '"before"', issue=issue)
        self.assertEqual(patch, source.replace(r"[^\\]", r"(?<![_\\])"))
        for answer in ['"unknown"', '"after"', '"arbitrary"']:
            with self.assertRaisesRegex(ValueError, "declined"):
                self.edit(source, task, answer, issue=issue)
        for other in [task.replace("backslash", "space"), "Do not " + task]:
            self.assertIsNone(self.edit(source, other, issue=issue))
            self.provider.generate.assert_not_called()

    def test_reverse_scan(self):
        source = ("def run(items):\r\n    found = None\r\n"
                  "    for value in reversed(items):\r\n        if value:\r\n"
                  "            found = value\r\n    return found\r\n")
        task = "Use nearest value in reverse order"
        issue = "AssertionError: True is not false"
        patch, cost, _ = self.edit(source, task, '"stop after first match"', issue=issue)
        self.assertEqual(patch, source.replace("    return", "            break\r\n    return"))
        self.assertEqual(cost, 6)
        for other in [source.replace("reversed", "iter"), source.replace("found = value", "found = 0"),
                      source.replace("found = value", "found = value; other()")]:
            self.assertIsNone(self.edit(other, task, issue=issue))
            self.provider.generate.assert_not_called()
        with self.assertRaisesRegex(ValueError, "declined"):
            self.edit(source, task, '"abstain"', issue=issue)

    def test_full_parse(self):
        source = ('def helper(t):\n    t.expect("END", expected="end")\n'
                  'def run(text):\n    """entry"""\n    return read(Tokenizer(text))\n')
        task = "Reject trailing input"
        issue = "AssertionError: InvalidInput not raised"
        patch, _, _ = self.edit(source, task, '"fix"', issue=issue)
        self.assertEqual(patch, source.replace('return read(Tokenizer(text))',
            'stream = Tokenizer(text)\n    parsed = read(stream)\n'
            '    stream.expect("END", expected="end of expression")\n    return parsed'))
        for other in [source.replace("END", "EOF"), source.replace("text", "stream"),
                      source.replace("Tokenizer", "Scanner")]:
            self.assertIsNone(self.edit(other, task, issue=issue))
            self.provider.generate.assert_not_called()
        for instruction, failure in [("Do not reject trailing input", issue),
                                     (task, "AssertionError: True is not false")]:
            self.assertIsNone(self.edit(source, instruction, issue=failure))
            self.provider.generate.assert_not_called()
        with self.assertRaisesRegex(ValueError, "declined"):
            self.edit(source, task, '"return True"', issue=issue)

    def test_input_guard_preserves_docstring_and_checks(self):
        source = ('def run(raw):\r\n    """parse"""\r\n'
                  '    lib.Amount(raw)\r\n    return raw.split(".")\r\n')
        issue = "in run\nAttributeError: 'Amount' object has no attribute 'split'"
        task = "Accept Amount instances and preserve text validation"
        patch, cost, _ = self.edit(source, task, '"normalize instance to text"', issue=issue)
        self.assertEqual(patch, source.replace("    lib.Amount(raw)",
            "    if isinstance(raw, lib.Amount):\r\n        raw = str(raw)\r\n    lib.Amount(raw)"))
        self.assertEqual(cost, 6)
        for failure in [issue.replace("run", "other"), issue.replace("Amount", "Coin"),
                        issue.replace("split", "strip"), issue + "\n" + issue]:
            self.assertIsNone(self.edit(source, task, issue=failure))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(source, task, tried=(patch,), issue=issue))
        self.provider.generate.assert_not_called()

    def test_empty_input_guard(self):
        issue = "in run\nAttributeError: 'NoneType' object has no attribute 'strip'"
        task = "Raise ValueError for missing or empty item"
        code = "def run(item):\n    return item.strip()\n"
        patch, _, _ = self.edit(code, task, '"reject missing and empty"', issue=issue)
        self.assertIn("if not item:\n        raise ValueError('empty item')", patch)
        unpack = "def run(item):\n    item, _, tail = item.partition('.')\n    return tail\n"
        result = self.edit(unpack, task, '"reject missing and empty"', issue=issue.replace("strip", "partition"))
        self.assertIn("if not item:", result[0])
        with self.assertRaisesRegex(ValueError, "Invalid input guard"):
            self.edit(code, task, '"invent code"', issue=issue)
        with self.assertRaisesRegex(ValueError, "declined"):
            self.edit(code, task, '"abstain"', issue=issue)
        for source in [code.replace("item):", "item, ValueError):"),
                       code.replace("return", "item = None\n    return"),
                       code.replace("return", "import os\n    return")]:
            self.assertIsNone(self.edit(source, task, issue=issue))
            self.provider.generate.assert_not_called()

    def test_comment_qualifier(self):
        code = "def run(token):\n    return (token.kind == 1\n            and token.valid)\n"
        issue = "AssertionError: True is not false"
        task = "Exclude comments in token.suffix but allow whitespace"
        patch, _, _ = self.edit(code, task, '"whitespace allowed"', issue=issue)
        self.assertIn("not token.suffix.strip() and (token.kind == 1)", patch)
        self.assertIn("and token.valid", patch)
        for request in [task.replace("token.", "other."), task + " and token.prefix"]:
            self.assertIsNone(self.edit(code, request, issue=issue))
            self.provider.generate.assert_not_called()

    def test_default_group(self):
        task = "Use default for missing inputs"
        patch, cost, _ = self.edit(self.guards, task)
        self.assertEqual(patch, self.guards.replace("not x", "x is None").replace("not y", "y is None"))
        self.assertEqual(cost, 6)
        self.assertIsNone(self.edit(self.guards, task, tried=(patch,)))
        self.provider.generate.assert_not_called()

    def test_invalid_reply(self):
        with self.assertRaises(ValueError):
            self.edit(self.guards, "Keep zero when applying defaults", '"custom()"')

    def test_no_ambiguous_edits(self):
        for source, task in [
                (self.guards.replace("y = fallback", "y = 1"), "Keep zero with defaults"),
                (self.guards, "Never change zero default"),
                (self.predicate.replace("return True", "return 1"), "boolean result"),
                (self.predicate + "    return None\n", "boolean result"),
                (self.predicate.replace("return True", "yield True"), "boolean result"),
                (self.quotes, "Strip double quotes"),
                (self.quotes.replace("s[0]", "s"), "Accept backticks")]:
            self.assertIsNone(self.edit(source, task))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(self.predicate, "boolean result", issue="TypeError: bad"))

    def test_fallthrough_and_suffix(self):
        code = self.predicate + "# next\n"
        patch, cost, _ = self.edit(code, "Return a boolean")
        self.assertEqual(patch, self.predicate + "    return False\n# next\n")
        self.assertEqual(cost, 0)

    def test_quote_membership(self):
        patch, cost, _ = self.edit(self.quotes, "Support backticks")
        self.assertIn(repr(chr(96)), patch)
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()

    def test_cached_attribute_reads_once(self):
        code = ("def run(item, limit):\r\n"
                "    if hasattr(item, 'size'):\r\n"
                "        return item.size  # count\r\n"
                "    return 1\r\n")
        task = "Use limit when cached size is None"
        patch, cost, _ = self.edit(code, task)
        self.assertIn("_cached_value = item.size\r\n", patch)
        self.assertIn("is not None else limit  # count", patch)
        self.assertEqual(patch.count("item.size"), 1)
        self.assertEqual(cost, 6)
        for unsafe in (code.replace("'size'", "'other'"), code.replace("item,", "item, _cached_value,"),
                       code.replace("item.size", "item.size()")):
            self.assertIsNone(self.edit(unsafe, task))
        self.assertIsNone(self.edit(code, task, tried=(patch,)))

    def test_separator_choices(self):
        code = "def run(x):\n    return x.replace('.', '_').replace('-', '_')\n"
        task = "Normalize spaces like dots"
        patch, cost, _ = self.edit(code, task, '"space"')
        self.assertEqual(patch, code.rstrip() + ".replace(' ', '_')\n")
        self.assertEqual(cost, 6)
        self.assertIsNone(self.edit(code, "Normalize spaces and tabs"))
        self.assertIsNone(self.edit(code.replace("'.', '_'", "'.', '/'"), task))
        with self.assertRaises(ValueError):
            self.edit(code, task, '"exec()"')

    def test_config_reference(self):
        code = "class prefs:\n    NAME = 'a'\n\ndef run(x):\n    return None\n"
        task = "Return the configured prefs.NAME"
        patch, cost, _ = self.edit(code, task)
        self.assertEqual(patch, code.replace("return None", "return prefs.NAME"))
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
        for bad in (task + " or prefs.OTHER", task.replace("NAME", "OTHER"),
                    task.replace("prefs", "unknown")):
            self.assertIsNone(self.edit(code, bad))
        self.assertIsNone(self.edit(code.replace("run(x)", "run(prefs)"), task))

    def test_container_guard(self):
        code = "def run(x):\n    if isinstance(x, list):\n        return all(x)\n    return x()\n"
        issue = "TypeError: 'tuple' object is not callable"
        task = "Handle tuples like lists"
        patch, cost, _ = self.edit(code, task, issue=issue)
        self.assertEqual(patch, code.replace("x, list", "x, (list, tuple)"))
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
        for bad in ("Reject tuples like lists", "Handle sets like lists", "Handle tuples"):
            self.assertIsNone(self.edit(code, bad, issue=issue))
        self.assertIsNone(self.edit(code, task, issue=issue + "\n" + issue))
        self.assertIsNone(self.edit(code.replace("run(x)", "run(x, tuple)"), task, issue=issue))
        self.assertIsNone(self.edit(code, task, issue=issue, tried=(patch,)))

    def test_call_argument(self):
        code = "def run(*, name=DEFAULT):\r\n    return convert(name)\r\n"
        task = "Use default for name if None"
        patch, cost, _ = self.edit(code, task, '"None only"')
        self.assertIn("convert(DEFAULT if name is None else name)\r\n", patch)
        self.assertEqual(cost, 6)
        self.assertIsNone(self.edit(code.replace("convert(name)", "convert(name, name)"), task))
        self.assertIsNone(self.edit(code.replace("DEFAULT", "get_default()"), task))
        self.assertIsNone(self.edit(code.replace("name=DEFAULT", "name=DEFAULT, DEFAULT=None"), task))
        with self.assertRaises(ValueError):
            self.edit(code, task, '"unknown"')

    def test_versioned_path(self):
        code = ("def run():\n"
                "    base = directory('app', version=VERSION)\n"
                "    path = Path(options.get('folder', base))\n"
                "    return path\n")
        task = "Use VERSION as a version subdirectory for both paths"
        patch, cost, _ = self.edit(code, task)
        self.assertEqual(patch, code.replace(", version=VERSION", "").replace("return path", "return path / VERSION"))
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
        for other in ("options.get('folder', other)", "options.pop('folder', base)"):
            self.assertIsNone(self.edit(code.replace("options.get('folder', base)", other), task))
        self.assertIsNone(self.edit(code.replace("return path", "return base"), task))
        self.assertIsNone(self.edit(code, "Avoid " + task))
        self.assertIsNone(self.edit(code, task, tried=(patch,)))

    def test_integer_boundary(self):
        code = "def run(limit: int):\n    if not limit: return 0\n    return limit\n"
        task = "Return 0 for zero and negative limits"
        choice = '"negative"'
        patch, cost, _ = self.edit(code, task, choice)
        self.assertEqual(patch, code.replace("not limit", "limit <= 0"))
        self.assertEqual(cost, 6)
        self.assertIsNone(self.edit(code, task, choice, tried=(patch,)))
        self.assertIsNone(self.edit(code, task + " and positive limits"))
        self.assertEqual(self.edit(code, task.replace("negative", "positive"), '"positive"')[0],
                         code.replace("not limit", "limit >= 0"))
        for other in (code.replace(": int", ": str"), code.replace("if", "limit = 4\n    if"),
                      code.replace("return limit", "if not limit: return 1")):
            self.assertIsNone(self.edit(other, task))
            self.provider.generate.assert_not_called()

    def test_os_error_evidence(self):
        code = """def run():
    try:
        make()
    except OSError as err:
        if err.errno == errno.EPERM:
            return False
        raise
"""
        task = "Handle EACCES like EPERM"
        issue = "    make(errno.EACCES)\nOSError: [Errno 2] denied"
        patch, cost, _ = self.edit(code, task, issue=issue)
        self.assertEqual(patch, code.replace("== errno.EPERM", "in (errno.EPERM, errno.EACCES)"))
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(code, task, issue=issue, tried=(patch,)))
        for source, request, error in (
                (code, task, issue.replace("EACCES", "EIO")),
                (code, "Never " + task, issue),
                (code, task, issue + "\n" + issue),
                (code.replace("err.errno", "other.errno"), task, issue),
                (code.replace("raise", "return True"), task, issue)):
            self.assertIsNone(self.edit(source, request, issue=error))

    def test_single_delimiter(self):
        code = "def run(value: str) -> str:\r\n    return value\r\n"
        task = "Double a single trailing slash"
        issue = "AssertionError: 'abc/' != 'abc//'"
        patch, cost, _ = self.edit(code, task, issue=issue)
        self.assertIn("value.endswith('/') and not value.endswith('//')", patch)
        self.assertTrue(patch.endswith("else value\r\n"))
        self.assertEqual(cost, 0)
        self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(code, task, issue=issue, tried=(patch,)))
        for error in [issue.replace("abc//", "xyz//"), issue.replace("/", ":"),
                      "AssertionError: 'a//' != 'a///'", issue + "\n" + issue]:
            self.assertIsNone(self.edit(code, task, issue=error))
        self.assertIsNone(self.edit(code, "Avoid " + task, issue=issue))
        self.assertIsNone(self.edit(code.replace("-> str", "-> bytes"), task, issue=issue))

    def test_named_object_fallback(self):
        source = "def run(obj):\r\n    return obj.__class__.__name__\r\n"
        task = "Prefer instance attribute __name__ with class fallback when missing"
        patch, tokens, _ = self.edit(source, task, '"missing"')
        self.assertEqual(tokens, 6)
        self.assertEqual(patch, source.replace("obj.__class__.__name__",
                         "getattr(obj, '__name__', obj.__class__.__name__)"))
        self.assertIsNone(self.edit(source, task, tried=(patch,)))
        self.provider.generate.assert_not_called()
        for other in (source.replace("obj):", "obj, getattr):"),
                      source.replace("__class__", "other"),
                      source.replace("return", "obj = None\n    return"),
                      source.replace("obj.__class__", "other.__class__")):
            self.assertIsNone(self.edit(other, task))
        self.assertIsNone(self.edit(source, "Never " + task))
        self.assertIsNone(self.edit(source, task.replace("__name__", "__qualname__")))
        with self.assertRaises(ValueError):
            self.edit(source, task, '"eval()"')

    def test_scheme_key_requires_matching_assertion(self):
        source = """def run(host, table):
    table[f'http://*{host}'] = None
    return table
"""
        task = "Keep explicit scheme keys and preserve wildcard prefixes for domains"
        issue = "AssertionError: {'http://*https://x.test': None} != {'https://x.test': None}"
        patch, tokens, _ = self.edit(source, task, issue=issue)
        self.assertIn("table[host if '://' in host else f'http://*{host}']", patch)
        self.assertNotIn("x.test", patch)
        self.assertEqual(tokens, 0)
        self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(source, task, tried=(patch,), issue=issue))
        for error in (issue.replace("http://*", "all://*"), issue.replace("x.test", "z.test", 1),
                      issue.replace("https://", "")):
            self.assertIsNone(self.edit(source, task, issue=error))
        for code in (source.replace("{host}", "{host!r}"), source.replace("{host}", "{host.name}"),
                     source.replace("return table", "table[f'http://*{other}'] = None")):
            self.assertIsNone(self.edit(code, task, issue=issue))

    def test_url_proof(self):
        code = "def run(x):\n    return escape(quote(x))\n"
        task = "Return URL with literal query separators"
        error = "AssertionError: 'x&amp;y' != 'x&y'"
        patch, cost, _ = self.edit(code, task, issue=error)
        self.assertEqual(patch, code.replace("escape(quote(x))", "quote(x)"))
        self.assertEqual(cost, 0)
        self.assertIsNone(self.edit(code, task, issue=error.replace("x&y", "z&y")))
        self.assertIsNone(self.edit(code.replace("quote", "format"), task, issue=error))
        self.assertIsNone(self.edit(code, task, issue=error, tried=(patch,)))

    def test_lookup_pair(self):
        code = """def run(key):
    try:
        item = get(key)
    except LookupError:
        return key
    if item is None:
        return key
    return item
"""
        task = "Return None on lookup errors and missing items"
        issue = "AssertionError: 'abc' is not None"
        patch, cost, _ = self.edit(code, task, issue=issue)
        self.assertEqual(patch, code.replace("return key", "return None"))
        self.assertEqual(cost, 6)
        from forgepad.focus import RejectedFunction
        with self.assertRaises(RejectedFunction) as rejected:
            self.edit(code, task, '"abstain"', issue=issue)
        self.assertEqual(rejected.exception.tokens, 6)
        for changed in (code.replace("get(key)", "get(other)"),
                        code.replace("item is None", "other is None"),
                        code.replace("item is None", "item is None and flag")):
            self.assertIsNone(self.edit(changed, task, issue=issue))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(code, task, issue=issue, tried=(patch,)))
        self.assertIsNone(self.edit(code.replace("return key", "return other", 1), task, issue=issue))
        self.assertIsNone(self.edit(code, task, issue="AssertionError: wrong"))

    def test_empty_columns(self):
        code = """def run(keys, values=None):
    if values is None:
        keys, values = unzip(keys)
    return dict(zip(keys, values))
"""
        issue = "ValueError: not enough values to unpack (expected 2, got 0)"
        task = "Return empty dictionary for empty pairs"
        answer = '"empty columns"'
        patch, cost, _ = self.edit(code, task, answer, issue=issue)
        self.assertEqual(cost, 6)
        self.assertEqual(patch, code.replace('unzip(keys)', 'unzip(keys) or ((), ())'))
        self.assertIsNone(self.edit(code, task, answer, tried=(patch,), issue=issue))
        for changed in (code.replace("unzip(keys)", "unzip(rows)"),
                        code.replace("values is None", "not values"),
                        code.replace("zip(keys, values)", "zip(values, keys)")):
            self.assertIsNone(self.edit(changed, task, answer, issue=issue))
            self.provider.generate.assert_not_called()
        self.assertIsNone(self.edit(code, task, answer, issue=issue.replace('got 0', 'got 1')))

    def test_unique_display(self):
        code = "def run(items):\n    return ', '.join([repr(x) for x in items])\n"
        task = "Return distinct representations"
        issue = """AssertionError: "'x', 'x'" != "'x'" """
        issue = issue.strip()
        answer = '"unique representations"'
        patch, cost, _ = self.edit(code, task, answer, issue=issue)
        self.assertEqual(cost, 6)
        self.assertEqual(patch, code.replace("[repr(x) for x in items]", "dict.fromkeys([repr(x) for x in items])"))
        self.assertIsNone(self.edit(code, task, answer, tried=(patch,), issue=issue))
        self.assertIsNone(self.edit(code, task, answer, issue=issue.replace('x', 'y', 1)))
        for changed in (code.replace("repr", "transform"), code.replace("items):", "items, dict):"),
                        code.replace("in items]", "in items if x]")):
            self.assertIsNone(self.edit(changed, task, answer, issue=issue))
            self.provider.generate.assert_not_called()

    def test_label_filter(self):
        code = """def run(xs, hidden):
    return [x for x in xs if not (x.custom_name or x.resultsName or isinstance(x, hidden))]
"""
        task = "Keep custom names and result names visible. Exclude only hidden types."
        issue = "AssertionError: 0 != 1"
        answer = '"exclude only types"'
        patch, cost, _ = self.edit(code, task, answer, issue=issue)
        self.assertEqual(cost, 6)
        self.assertEqual(patch, code.replace('x.custom_name or x.resultsName or ', ''))
        self.assertIsNone(self.edit(code, task, answer, tried=(patch,), issue=issue))
        for changed in (code.replace('custom_name', 'ownerName'), code.replace('resultsName', 'disabled'),
                        code.replace('isinstance(x', 'isinstance(y'), code.replace(' or ', ' and ')):
            self.assertIsNone(self.edit(changed, task, answer, issue=issue))
            self.provider.generate.assert_not_called()
