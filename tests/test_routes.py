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

    def test_filter(self):
        for label in ("x-api-key: ", "Authorization: Bearer ", "FORGEPAD_KEY="):
            self.assertNotIn("demovalue", clean(label + "demovalue123456789"))
