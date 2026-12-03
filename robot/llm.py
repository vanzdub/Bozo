"""Optional language model (Gemini free tier). Off unless GEMINI_API_KEY is set.

Hard daily cap shared by fact-checks and speech (speech may use at most
LLM_SPEECH_SHARE of it, so fact-checks come first). Any failure returns None and
the caller falls back to rules. The key is read from the environment only and
never sent to the browser.
"""
import json
import re
import urllib.error
import urllib.request

from . import config

API = "https://generativelanguage.googleapis.com/v1beta"


_HINTS = {400: "(Google didn't accept the key: copy the whole key with 'Copy key' in AI Studio)",
          401: "(Google didn't accept the key)", 403: "(the key isn't allowed to use Gemini)",
          404: "(model not available for this key: set GEMINI_MODEL)", 429: "(free-tier quota used up for now)"}
# Preferred models, best first. Google retires model names over time and new keys
# can't use retired ones, so on a 404 we ask Google which models this key can use.
PREFERRED = ("flash-lite", "flash")


class LLMError(Exception):
    def __init__(self, code, message=""):
        super().__init__(code)
        self.code, self.message = code, message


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
        if purpose == "chat":
            return self.store.counter_get("llm_chat", day) < int(self.cap * config.LLM_CHAT_SHARE)
        if purpose == "act":
            return self.store.counter_get("llm_act", day) < int(self.cap * config.LLM_ACT_SHARE)
        return True

    def ask(self, prompt, purpose, day, max_tokens=60, temperature=0.2):
        if not self.enabled or not self._room(purpose, day):
            return None
        self.store.counter_add("llm_calls", day, 1)
        if purpose == "speech":
            self.store.counter_add("llm_speech", day, 1)
        if purpose == "chat":
            self.store.counter_add("llm_chat", day, 1)
        if purpose == "act":
            self.store.counter_add("llm_act", day, 1)
        try:
            text = self.transport(prompt, max_tokens, temperature)
        except Exception as e:  # network, quota, bad key, model renamed...
            code = getattr(e, "code", "")   # e.g. 400 bad key, 404 model retired, 429 quota
            print("[llm] failed:", type(e).__name__, code, _HINTS.get(code, ""), getattr(e, "message", ""))
            return None
        if not text:
            return None
        text = " ".join(str(text).split())
        return text[:240] or None

    def _http(self, prompt, max_tokens, temperature):
        try:
            return self._generate(prompt, max_tokens, temperature)
        except LLMError as e:
            if e.code != 404 or config.GEMINI_MODEL_SET:
                raise
            new = self.pick_model()          # the default was retired: use one this key can reach
            if not new or new == self.model:
                raise
            print("[llm] model %s isn't available, using %s" % (self.model, new))
            self.model = new
            return self._generate(prompt, max_tokens, temperature)

    def _call(self, url, body=None):
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/json", "x-goog-api-key": self.key})   # works for AIza and AQ. keys
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read(20000).decode("utf-8", "replace"))["error"]["message"]
            except Exception:
                msg = ""
            raise LLMError(e.code, " ".join(str(msg).split())[:200]) from None

    def _generate(self, prompt, max_tokens, temperature):
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }).encode()
        data = self._call(API + "/models/%s:generateContent" % self.model, body)
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def pick_model(self):
        """Ask Google which models this key may use and choose a small, cheap one."""
        try:
            data = self._call(API + "/models?pageSize=200")
        except Exception:
            return None
        return choose_model(data.get("models") or [])


def choose_model(models):
    names = [m.get("name", "").split("/")[-1] for m in models
             if "generateContent" in (m.get("supportedGenerationMethods") or [])]
    names = [n for n in names if n.startswith("gemini") and not any(
        w in n for w in ("preview", "exp", "image", "tts", "audio", "live", "embedding", "thinking"))]
    for want in PREFERRED:
        hits = sorted((n for n in names if want in n), key=_version, reverse=True)
        if hits:
            return hits[0]
    return None


def _version(name):
    nums = re.findall(r"\d+(?:\.\d+)?", name)
    return float(nums[0]) if nums else 0.0
