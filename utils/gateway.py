"""Send one prompt to one model through the HKU ITS student API gateway (https://api.hku.hk).

One subscription key reaches several provider families, each with its own request and response shape; this module
hides that difference. Every request is a single user message with no system prompt. Retries happen only for transport
problems (network errors, HTTP 429 and 5xx), never to get a different answer, and the attempt count is returned.

Limits measured on the gateway: 3 requests per minute per model, about 700 calls a day for the whole subscription,
and 500k AI Credits a month counted in tokens.
"""
import os
import time

import requests

ENDPOINTS = {
    "openai":   "https://api.hku.hk/openai/student/deployments/{model}/chat/completions?api-version=2025-04-01-preview",
    "deepseek": "https://api.hku.hk/foundry/student/models/chat/completions",
    "gemini":   "https://api.hku.hk/gemini/student/{model}:generateContent",
    "claude":   "https://api.hku.hk/claude/student/model/{model}/converse",
}


class QuotaExhausted(RuntimeError):
    """403 call-volume quota or 400 'Insufficient token': stop for today."""


def read_key():
    """The HKU ITS subscription key, read from the environment variable HKU_SUBSCRIPTION_KEY (never stored here)."""
    key = os.environ.get("HKU_SUBSCRIPTION_KEY", "").strip()
    if not key:
        raise SystemExit("no HKU subscription key: set HKU_SUBSCRIPTION_KEY")
    return key


class Gateway:
    def __init__(self, provider, model, max_tokens=30, temperature=0.0, extra=None, rpm=3):
        self.provider, self.model, self.max_tokens, self.temperature = provider, model, max_tokens, temperature
        self.extra = extra or {}
        self.url = ENDPOINTS[provider].replace("{model}", model)
        key = read_key()
        self.headers = {"Content-Type": "application/json", "Ocp-Apim-Subscription-Key": key, "api-key": key}
        self.interval = 60.0 / rpm + 1.0
        self._next = 0.0

    def body(self, prompt):
        if self.provider in ("openai", "deepseek"):
            b = {"messages": [{"role": "user", "content": prompt}], "max_tokens": self.max_tokens,
                 "temperature": self.temperature}
            if self.provider == "deepseek":
                b["model"] = self.model
        elif self.provider == "gemini":
            b = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                 "generationConfig": {"maxOutputTokens": self.max_tokens, "temperature": self.temperature}}
        else:   # claude on Bedrock: Anthropic message format
            b = {"anthropic_version": "bedrock-2023-05-31", "max_tokens": self.max_tokens, "temperature": self.temperature,
                 "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}]}
        return _merge(b, self.extra)

    @staticmethod
    def parse(resp):
        """(text, finish_reason, total_tokens) from any of the response shapes."""
        u = resp.get("usage") or resp.get("usageMetadata") or {}
        tokens = int(u.get("total_tokens") or u.get("totalTokenCount") or u.get("totalTokens") or 0)
        if isinstance(resp.get("choices"), list):
            c = resp["choices"][0]
            return (c.get("message") or {}).get("content") or "", c.get("finish_reason"), tokens
        if isinstance(resp.get("candidates"), list):
            c = resp["candidates"][0]
            parts = (c.get("content") or {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts if not p.get("thought")), c.get("finishReason"), tokens
        msg = (resp.get("output") or {}).get("message") or {}
        return "".join(p.get("text", "") for p in msg.get("content", [])), resp.get("stopReason"), tokens

    def ask(self, prompt, attempts=6):
        """{'text', 'finish_reason', 'tokens', 'attempts', 'status'}; raises QuotaExhausted or RuntimeError."""
        body = self.body(prompt)
        for attempt in range(1, attempts + 1):
            wait = self._next - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._next = time.monotonic() + self.interval
            try:
                r = requests.post(self.url, headers=self.headers, json=body, timeout=120)
            except requests.RequestException as e:
                print(f"   network error {type(e).__name__}, retrying")
                time.sleep(min(15 * 2 ** attempt, 120))
                continue
            if r.status_code == 429 or r.status_code >= 500:
                print(f"   HTTP {r.status_code}, retrying: {r.text[:100]}")
                time.sleep(min(15 * 2 ** attempt, 120))
                continue
            if (r.status_code == 403 and "quota" in r.text.lower()) or \
               (r.status_code == 400 and "insufficient token" in r.text.lower()):
                raise QuotaExhausted(r.text[:200])
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
            resp = r.json()
            text, finish, tokens = self.parse(resp)
            return {"text": text, "finish_reason": finish, "tokens": tokens, "attempts": attempt, "status": 200,
                    "served_model": resp.get("model") or resp.get("modelVersion")}   # Bedrock does not report one
        raise RuntimeError(f"gave up after {attempts} attempts")


def _merge(a, b):
    for k, v in b.items():
        a[k] = _merge(dict(a.get(k, {})), v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return a
