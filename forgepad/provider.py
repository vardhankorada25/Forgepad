"""Explicit inference routes. No proxy inheritance, redirects or cloud fallback."""
import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

DEFAULT = "qwen2.5-coder:1.5b"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Provider:
    def __init__(self, base=None, remote=False, retries=1):
        self.native = base is None
        self.base = (base or "http://127.0.0.1:11434/api").rstrip("/")
        self.anthropic = self.base == "https://api.anthropic.com/v1"
        url = urlsplit(self.base)
        if (url.username is not None or url.query or url.fragment or not url.hostname
                or "\\" in self.base or any(ord(c) < 33 for c in self.base)):
            raise ValueError("Invalid endpoint")
        self.remote = url.hostname not in ("127.0.0.1", "::1")
        if self.remote and (not remote or url.scheme != "https"):
            raise ValueError("External inference requires --remote and HTTPS")
        if url.scheme not in ("https", "http"):
            raise ValueError("HTTP(S) required")
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        self.retries = retries
        self.rate = {}
        self.calls_left = 5
        self.on_chunk = None
        self.cancelled = None
        self.vault = False
        self.usage = [0, 0]
        self.performance = {}

    def estimate_usd(self, input_price, output_price):
        """User-supplied USD rates per million reported tokens."""
        import math
        prices = (input_price, output_price)
        if any(type(rate) not in (int, float) or not 0 <= rate <= 1e12
               or not math.isfinite(rate) for rate in prices):
            raise ValueError("Use finite nonnegative prices up to 1e12")
        if not sum(self.usage):
            return None
        return sum(tokens * rate for tokens, rate in zip(self.usage, prices)) / 1_000_000

    def describe(self, model):
        if not self.native:
            return {"name": model, "listed": model in self.models(), "capabilities": "unknown"}
        if model not in self.models():
            raise ValueError("Unknown local model")
        info = self.request("/show", {"model": model})
        return {"name": model, "capabilities": info.get("capabilities", []),
                "details": info.get("details", {}),
                "context": next((v for k,v in info.get("model_info", {}).items()
                                 if k.endswith(".context_length")), None)}

    def stream(self, response):
        parts = []
        size = 0
        for line in response:
            if self.cancelled and self.cancelled.is_set():
                raise InterruptedError("Generation cancelled")
            size += len(line)
            if size > 4_000_000:
                raise ValueError("Response too large")
            frame = json.loads(line)
            if frame.get("error"):
                raise ValueError("Local inference failed")
            text = frame.get("message", {}).get("content", "")
            parts.append(text)
            self.on_chunk(text)
            if frame.get("done"):
                frame["message"] = {"content": "".join(parts)}
                return frame
        raise ValueError("Incomplete stream")

    def request(self, path, data=None):
        headers = {"Content-Type": "application/json"}
        if self.remote:
            key = os.environ.get("FORGEPAD_KEY")
            if self.vault:
                import keyring
                key = keyring.get_password("Forgepad", self.base)
            if not key:
                raise ValueError("Set FORGEPAD_KEY for this session")
            if self.anthropic:
                headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
            else:
                headers["Authorization"] = "Bearer " + key
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.base + path, body, headers)
        for attempt in range(self.retries + 1):
            if self.remote:
                if self.calls_left <= 0:
                    raise ValueError("Remote request limit reached")
                self.calls_left -= 1
            try:
                with self.http.open(req, timeout=150 if data else 8) as response:
                    self._record_limits(response.headers)
                    if data and data.get("stream"):
                        return self.stream(response)
                    return json.loads(response.read(4_000_000))
            except urllib.error.HTTPError as exc:
                exc.close()
                self._record_limits(exc.headers)
                wait = exc.headers.get("Retry-After", str(2 ** attempt))
                if (exc.code != 429 or attempt == self.retries or not wait.isdigit()
                        or int(wait) > 30):
                    raise
                time.sleep(max(2 ** attempt, int(wait)))

    def _record_limits(self, headers):
        self.rate = {k: v for k, v in headers.items()
                     if k.lower() == "retry-after" or "ratelimit" in k.lower()}

    def models(self):
        if self.native:
            return [m["name"] for m in self.request("/tags")["models"]
                    if not m.get("remote_host") and "cloud" not in m["name"].lower()]
        return [m["id"] for m in self.request("/models")["data"]]

    def generate(self, model, messages, *, choices=None, edit_lines=None, body_only=False):
        data = dict(model=model, messages=messages, stream=False)
        if self.native:
            if model not in self.models():
                raise ValueError("Select an installed local model using models")
            data.update(options=dict(num_ctx=4096, num_predict=1024, temperature=0,
                                     num_thread=4), keep_alive=0, stream=bool(self.on_chunk))
            if choices:
                data["format"] = {"type": "string", "enum": list(choices)}
                data["options"]["num_predict"] = 16
            if edit_lines:
                data["format"] = {
                    "type": "object", "additionalProperties": False,
                    "properties": {
                        "line": {"type": "integer", "enum": list(edit_lines)},
                        "action": {"type": "string", "enum": ["replace", "before", "after"]},
                        "code": {"type": "string"}},
                    "required": ["line", "action", "code"]}
            if body_only:
                data["format"] = {
                    "type": "object", "additionalProperties": False,
                    "properties": {"body": {"type": "string"}},
                    "required": ["body"]}
                data["options"]["num_predict"] = 512
            if model.startswith("qwen3"):
                data["think"] = False
            r = self.request("/chat", data)
            self.performance = {key: r[key] for key in (
                "load_duration", "total_duration", "prompt_eval_duration",
                "eval_duration", "prompt_eval_count", "eval_count")
                if type(r.get(key)) is int and r[key] >= 0}
            if r.get("done_reason") == "length":
                raise ValueError("Output truncated. Request a smaller edit.")
            usage = r.get("prompt_eval_count", 0) + r.get("eval_count", 0)
            self.usage[0] += r.get("prompt_eval_count", 0)
            self.usage[1] += r.get("eval_count", 0)
            return r["message"]["content"], usage
        if self.anthropic:
            data.update(max_tokens=1024, system=messages[0]["content"], messages=messages[1:])
            r = self.request("/messages", data)
            if r.get("stop_reason") != "end_turn" or any(
                    b.get("type") != "text" for b in r["content"]):
                raise ValueError("Expected a complete text response")
            usage = r.get("usage", {})
            counts = [usage.get(k, 0) for k in ("input_tokens", "output_tokens")]
            self.usage = [a+b for a,b in zip(self.usage, counts)]
            return "".join(b["text"] for b in r["content"]), sum(counts)
        data.update(temperature=0, max_tokens=1024)
        r = self.request("/chat/completions", data)
        usage = r.get("usage") or {}
        self.usage[0] += usage.get("prompt_tokens", 0)
        self.usage[1] += usage.get("completion_tokens", 0)
        choice = r["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("Incomplete compatible response")
        message = choice["message"]
        if message.get("tool_calls") or message.get("function_call") or not isinstance(message.get("content"), str):
            raise ValueError("Expected a text response without tool calls")
        return message["content"], (r.get("usage") or {}).get("total_tokens", 0)
