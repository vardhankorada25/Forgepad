import io
import json
import os
import unittest
from unittest.mock import patch
from forgepad.provider import Provider
from forgepad.core import clean


class Routes(unittest.TestCase):
    messages = [dict(role="system", content="rules"),dict(role="user", content="hi")]
    def test_messages(self):
        p = Provider("https://api.anthropic.com/v1",remote=True)
        raw = io.BytesIO(json.dumps(dict(stop_reason="end_turn",content=[dict(type="text",text="ok")],
                            usage=dict(input_tokens=2,output_tokens=1))).encode())
        raw.headers = {}
        with patch.dict(os.environ,FORGEPAD_KEY="fixture"),patch.object(
                p.http,"open",return_value=raw) as http:
            self.assertEqual(p.generate("demo",self.messages), ("ok",3))
            req = http.call_args.args[0]
            self.assertEqual(req.full_url,"https://api.anthropic.com/v1/messages")
            self.assertEqual(req.get_header("X-api-key"),"fixture")
            self.assertNotIn("Authorization",req.headers)
            body = json.loads(req.data)
            self.assertEqual(body["system"],"rules")
            self.assertEqual(body["messages"],self.messages[1:])
            self.assertEqual(p.usage,[2,1])

    def test_rate_limit_before_retry(self):
        from urllib.error import HTTPError
        provider = Provider("https://example.invalid/v1", remote=True, retries=0)
        headers = {"Retry-After": "8", "X-RateLimit-Remaining": "0", "Set-Cookie": "ignored"}
        failure = HTTPError(provider.base, 429, "Too many requests", headers, io.BytesIO())
        provider.rate = {"old": "stale"}
        with patch.dict(os.environ, FORGEPAD_KEY="fixture"), patch.object(
                provider.http, "open", side_effect=failure) as http:
            with self.assertRaises(HTTPError):
                provider.models()
            http.assert_called_once()
        self.assertEqual(provider.rate, {"Retry-After": "8", "X-RateLimit-Remaining": "0"})

    def test_tool_not_run(self):
        p = Provider("https://api.anthropic.com/v1",remote=True)
        with patch.object(p,"request",return_value=dict(stop_reason="tool_use")), \
                self.assertRaises(ValueError):
            p.generate("demo",self.messages)

    def test_partial_and_invalid_usage(self):
        p = Provider("https://example.invalid/v1", remote=True)
        response = dict(choices=[dict(finish_reason="stop", message=dict(content="ok"))],
                        usage=dict(prompt_tokens=8, completion_tokens=2))
        with patch.object(p, "request", return_value=response):
            self.assertEqual(p.generate("model", self.messages), ("ok", 10))
            self.assertIsNotNone(p.estimate_usd(1, 4))
            response["usage"] = dict(total_tokens=5)
            self.assertEqual(p.generate("model", self.messages), ("ok", 5))
            self.assertIsNone(p.estimate_usd(1, 4))
            for value in (-1, True, 1.5, "100", 10**20):
                response["usage"] = dict(prompt_tokens=value)
                with self.assertRaisesRegex(ValueError, "token usage"):
                    p.generate("model", self.messages)
            self.assertEqual(p.usage, [8, 2])

    def test_compatible_tool_response_rejected(self):
        p = Provider("https://example.invalid/v1", remote=True)
        response = dict(choices=[dict(finish_reason="stop", message=dict(content="ok", tool_calls=[{}]))])
        with patch.object(p, "request", return_value=response), self.assertRaises(ValueError):
            p.generate("model", self.messages)

    @unittest.skipUnless(os.environ.get("GITHUB_ACTIONS") == "true" and
                         os.environ.get("FORGEPAD_CI_VAULT") == "1", "hosted Windows fixture only")
    def test_hosted_windows_vault(self):
        import keyring
        import uuid
        from keyring.backends.Windows import WinVaultKeyring
        self.assertIsInstance(keyring.get_keyring(), WinVaultKeyring)
        provider = Provider("https://" + uuid.uuid4().hex + ".invalid/v1", remote=True)
        provider.vault = True
        value = uuid.uuid4().hex
        response = io.BytesIO(b'{"data":[]}')
        response.headers = {}
        keyring.set_password("Forgepad", provider.base, value)
        try:
            with patch.object(provider.http, "open", return_value=response) as transport:
                self.assertEqual(provider.models(), [])
                request = transport.call_args.args[0]
                self.assertEqual(request.get_header("Authorization"), "Bearer " + value)
        finally:
            keyring.delete_password("Forgepad", provider.base)
        self.assertIsNone(keyring.get_password("Forgepad", provider.base))

    def test_filter(self):
        for label in ("x-api-key: ", "Authorization: Bearer ", "FORGEPAD_KEY="):
            self.assertNotIn("demovalue", clean(label + "demovalue123456789"))
