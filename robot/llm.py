"""Optional language model (Gemini free tier). Off unless GEMINI_API_KEY is set.

Hard daily cap shared by fact-checks and speech (speech may use at most
LLM_SPEECH_SHARE of it, so fact-checks come first). Any failure returns None and
the caller falls back to rules. The key is read from the environment only and
never sent to the browser.
"""
import json
import urllib.request

from . import config


_HINTS = {400: "(the key looks wrong: AI Studio keys start with AIza)",
          403: "(the key isn't allowed to use Gemini)", 404: "(model name not found: set GEMINI_MODEL)",
          429: "(free-tier quota used up for now)"}


class LLM:
    def __init__(self, store, key=None, model=None, cap=None, transport=None):
        self.store = store
        self.key = config.GEMINI_API_KEY if key is None else key
        self.model = model or config.GEMINI_MODEL
        self.cap = config.LLM_DAILY_CAP if cap is None else cap
        self.transport = transport or self._http   # tests pass a fake

    @property
    def enabled(self):
        return bool(self.key) and self.cap > 0

    def _room(self, purpose, day):
        used = self.store.counter_get("llm_calls", day)
        if used >= self.cap:
            return False
        if purpose == "speech":
            speech = self.store.counter_get("llm_speech", day)
            return speech < int(self.cap * config.LLM_SPEECH_SHARE)
        return True

    def ask(self, prompt, purpose, day, max_tokens=60, temperature=0.2):
        if not self.enabled or not self._room(purpose, day):
            return None
        self.store.counter_add("llm_calls", day, 1)
        if purpose == "speech":
            self.store.counter_add("llm_speech", day, 1)
        try:
            text = self.transport(prompt, max_tokens, temperature)
        except Exception as e:  # network, quota, bad key, model renamed...
            code = getattr(e, "code", "")   # e.g. 400 bad key, 404 model renamed, 429 quota
            print("[llm] failed:", type(e).__name__, code, _HINTS.get(code, ""))
            return None
        if not text:
            return None
        text = " ".join(str(text).split())
        return text[:240] or None

    def _http(self, prompt, max_tokens, temperature):
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % self.model
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }).encode()
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/json", "x-goog-api-key": self.key})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
        return data["candidates"][0]["content"]["parts"][0]["text"]
