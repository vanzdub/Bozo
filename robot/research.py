"""Looking things up. The ONLY module that talks to the web for research.

Only fixed endpoints are used (Wikipedia search + page summary, Wikidata
entities). Visitor-supplied URLs are never fetched: the topic is sent as a
search query parameter, never as a URL.

Everything that comes back is untrusted data. We read a handful of plain-text
fields, strip markup, cap lengths and run the safety word filter. Nothing in a
fetched page can change what Bozo does; text is only compared, stored and shown
(escaped).

Wikimedia etiquette (checked 2026-12-02): descriptive User-Agent with contact,
one request at a time, respect Retry-After on 429/503.
"""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config
from .safety import check_research_text
from .textutil import STOPWORDS, clean_text, root, words

WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"

# Wikidata properties we use for simple structural checks
P_INSTANCE, P_SUBCLASS = "P31", "P279"
P_COUNTRY, P_BIRTHPLACE, P_CITIZEN, P_CAPITAL_OF = "P17", "P19", "P27", "P1376"
P_BIRTH, P_OCCUPATION, P_PART_OF = "P569", "P106", "P361"
CHAIN_DEPTH = 3


class ResearchUnavailable(Exception):
    """Network down, rate limited, or our own daily cap reached."""

    def __init__(self, why, retry_after=None):
        super().__init__(why)
        self.why = why
        self.retry_after = retry_after


def empty_result(topic):
    return {"topic": topic, "found": False, "title": "", "url": "", "description": "",
            "extract": "", "wikidata": None, "disambiguation": False}


def empty_page(title):
    return {"title": title, "found": False, "url": "", "description": "", "extract": "", "links": []}


def good_links(titles, extract, n=12):
    """Article links worth following: clean, safe, not lists or dates; ones named in the lead first."""
    lead = (extract or "").lower()
    out, seen = [], set()
    for t in titles:
        t = clean_text(t, 80)
        key = t.lower()
        if not t or key in seen or ":" in t or key.startswith(("list of", "outline of", "index of")) \
                or t.replace(" ", "").isdigit() or check_research_text(t) != t:
            continue
        seen.add(key)
        out.append(t)
    out.sort(key=lambda t: t.lower() not in lead)    # stable: lead links first
    return out[:n]


def best_title(topic, titles):
    """The search hit named like the topic ('turtles' -> Turtle), else the first hit.
    A hit that merely contains the word ('Bee sting', 'Bathers with a Turtle') only
    wins when nothing closer exists."""
    want = [root(w) for w in words(topic)]
    for t in titles:
        base = t.split(" (")[0]
        if [root(w) for w in words(base)] == want:
            return t
    return titles[0]


MAX_RESPONSE = 4_000_000   # bytes; bigger answers are refused, not cut off
CLAIMS_BATCH = 10          # entities per request when their claims are needed


class WikiResearcher:
    """Real lookups. `allow_call()` is a callback that enforces our own caps."""

    def __init__(self, allow_call=lambda: True, timeout=10):
        self.allow_call = allow_call
        self.timeout = timeout
        self.lock = threading.Lock()  # one request at a time
        self.calls = 0

    # ---------------------------------------------------------------- http
    def _get(self, url, params=None):
        if not self.allow_call():
            raise ResearchUnavailable("daily_cap")
        if params:
            url = url + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={
            "User-Agent": config.USER_AGENT, "Accept": "application/json"})
        with self.lock:
            self.calls += 1
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    raw = r.read(MAX_RESPONSE + 1)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code in (429, 503):
                    ra = e.headers.get("Retry-After")
                    raise ResearchUnavailable("rate_limited", float(ra) if ra and ra.isdigit() else 5.0)
                raise ResearchUnavailable("http_%d" % e.code)
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                raise ResearchUnavailable("network: %s" % (getattr(e, "reason", None) or type(e).__name__))
        # not a network problem: an answer we can't use
        if len(raw) > MAX_RESPONSE:
            raise ResearchUnavailable("response_too_big")
        try:
            return json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            raise ResearchUnavailable("bad_response")

    # ---------------------------------------------------------------- lookups
    def _summary(self, title):
        return self._get(WIKI_SUMMARY + urllib.parse.quote(clean_text(title, 200).replace(" ", "_"), safe=""))

    def lookup(self, topic):
        """The page about `topic`: its own article when one has that exact name
        ("bee" -> Bee, not Bee sting), else the search hit whose title matches
        best, else the top hit."""
        res = empty_result(topic)
        topic = clean_text(topic, 100)
        summ = None
        if topic and len(topic.split()) <= 4 and ":" not in topic and \
                any(w not in STOPWORDS for w in words(topic)):
            summ = self._summary(topic[:1].upper() + topic[1:])
            if summ and (summ.get("type") == "disambiguation" or not summ.get("title")):
                summ = None
        if not summ:
            data = self._get(WIKI_API, {"action": "query", "list": "search", "srsearch": topic,
                                        "srlimit": 5, "format": "json", "formatversion": 2})
            hits = ((data or {}).get("query") or {}).get("search") or []
            titles = [clean_text(h.get("title", ""), 200) for h in hits if h.get("title")]
            if not titles:
                return res
            summ = self._summary(best_title(topic, titles))
        if not summ:
            return res
        title = clean_text(summ.get("title", ""), 200)
        res["found"] = True
        res["title"] = clean_text(summ.get("title", title), 200)
        res["description"] = check_research_text(summ.get("description", ""))[:200]
        res["extract"] = check_research_text(summ.get("extract", ""))
        res["disambiguation"] = summ.get("type") == "disambiguation"
        page = (((summ.get("content_urls") or {}).get("desktop") or {}).get("page") or "")
        # only keep links that point where we expect
        res["url"] = page if page.startswith("https://en.wikipedia.org/wiki/") else \
            "https://en.wikipedia.org/wiki/" + urllib.parse.quote(res["title"].replace(" ", "_"))
        qid = summ.get("wikibase_item")
        if qid and str(qid)[1:].isdigit():
            res["wikidata"] = self._wikidata(str(qid))
        return res

    def browse(self, title=None, query=None):
        """One page for his own computer: a Wikipedia summary plus the article links on it.

        `query` is a search (his own topic, sent as a parameter); `title` is a link he
        followed from a Wikipedia page he already read. Only Wikipedia endpoints.
        """
        if not title:
            data = self._get(WIKI_API, {"action": "query", "list": "search", "srsearch": (query or "")[:100],
                                        "srlimit": 1, "format": "json", "formatversion": 2})
            hits = ((data or {}).get("query") or {}).get("search") or []
            if not hits:
                return empty_page(query or "")
            title = hits[0].get("title", "")
        title = clean_text(title, 200)
        summ = self._get(WIKI_SUMMARY + urllib.parse.quote(title.replace(" ", "_"), safe=""))
        if not summ or summ.get("type") == "disambiguation":
            return empty_page(title)
        page = empty_page(title)
        page["found"] = True
        page["title"] = clean_text(summ.get("title", title), 200)
        page["description"] = check_research_text(summ.get("description", ""))[:200]
        page["extract"] = check_research_text(summ.get("extract", ""))
        page["url"] = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_"))
        data = self._get(WIKI_API, {"action": "query", "prop": "links", "titles": page["title"], "plnamespace": 0,
                                    "pllimit": 200, "format": "json", "formatversion": 2})
        pages = ((data or {}).get("query") or {}).get("pages") or []
        raw = [l.get("title", "") for p in pages[:1] for l in (p.get("links") or [])]
        page["links"] = good_links(raw, page["extract"])
        return page

    def _entities(self, ids, props="claims|labels|aliases", batch=50):
        """Fetch entities. Countries and the like are huge with claims, so callers
        ask for labels only where that is enough, and claims come in small batches."""
        out = {}
        ids = list(ids)[:50]
        for i in range(0, len(ids), batch):
            data = self._get(WIKIDATA_API, {"action": "wbgetentities", "ids": "|".join(ids[i:i + batch]),
                                            "props": props, "languages": "en", "format": "json"})
            out.update((data or {}).get("entities") or {})
        return out

    @staticmethod
    def _claim_ids(ent, prop):
        out = []
        for c in (ent.get("claims") or {}).get(prop, [])[:10]:
            v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
            if isinstance(v, dict) and "id" in v:
                out.append(v["id"])
        return out

    @staticmethod
    def _label(ent):
        return clean_text(((ent.get("labels") or {}).get("en") or {}).get("value", ""), 100).lower()

    def _wikidata(self, qid):
        ents = self._entities([qid])
        ent = ents.get(qid)
        if not ent:
            return None
        wd = {"id": qid, "label": self._label(ent), "aliases": [], "isa": [], "country": [],
              "birthplace": [], "citizenship": [], "capital_of": [], "occupation": [],
              "part_of": [], "birth_year": None}
        wd["aliases"] = [clean_text(a.get("value", ""), 60).lower()
                         for a in ((ent.get("aliases") or {}).get("en") or [])[:8]]
        for c in (ent.get("claims") or {}).get(P_BIRTH, [])[:1]:
            v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}
            t = str(v.get("time", ""))
            if len(t) > 5 and t[1:5].isdigit():
                wd["birth_year"] = int(t[1:5]) * (-1 if t.startswith("-") else 1)
        want = {"country": P_COUNTRY, "birthplace": P_BIRTHPLACE, "citizenship": P_CITIZEN,
                "capital_of": P_CAPITAL_OF, "occupation": P_OCCUPATION, "part_of": P_PART_OF}
        related = {k: self._claim_ids(ent, p) for k, p in want.items()}
        level = self._claim_ids(ent, P_INSTANCE) + self._claim_ids(ent, P_SUBCLASS)
        seen = {qid}
        first = True
        for _ in range(CHAIN_DEPTH):
            ids = [i for i in dict.fromkeys(level) if i not in seen]
            extra = [i for ids_ in related.values() for i in ids_] if first else []
            if not ids and not extra:
                break
            got = self._entities(ids[:30], batch=CLAIMS_BATCH) if ids else {}
            if extra:   # places, countries, jobs: only their names are needed
                got.update({k: v for k, v in self._entities(list(dict.fromkeys(extra))[:50], "labels").items()
                            if k not in got})
            if first:
                for k, ids_ in related.items():
                    wd[k] = [self._label(got[i]) for i in ids_ if i in got and self._label(got[i])]
                first = False
            nxt = []
            for i in ids:
                seen.add(i)
                e = got.get(i)
                if not e:
                    continue
                lab = self._label(e)
                if lab:
                    wd["isa"].append(lab)
                nxt += self._claim_ids(e, P_INSTANCE)[:3] + self._claim_ids(e, P_SUBCLASS)[:3]
            level = nxt
        wd["isa"] = wd["isa"][:40]
        return wd


class FakeResearcher:
    """Canned answers for tests and simulations. No network."""

    def __init__(self, pages=None, fail=False):
        self.pages = {k.lower(): v for k, v in (pages or {}).items()}
        self.fail = fail
        self.calls = 0

    def browse(self, title=None, query=None):
        self.calls += 3
        if self.fail:
            raise ResearchUnavailable("network: fake")
        key = (title or query or "").lower().strip()
        p = None
        for k in (key, key.rstrip("s"), key + "s"):
            if k in self.pages:
                p = self.pages[k]
                break
        if not p:
            return empty_page(title or query or "")
        page = empty_page(p.get("title", key))
        page.update({k: p[k] for k in ("title", "url", "description", "extract") if k in p})
        page["found"] = True
        page["links"] = good_links(p.get("links") or [], page["extract"])
        return page

    def lookup(self, topic):
        self.calls += 3  # search + summary + wikidata, roughly like the real one
        if self.fail:
            raise ResearchUnavailable("network: fake")
        key = topic.lower().strip()
        for k in (key, key.rstrip("s"), key + "s"):
            if k in self.pages:
                res = empty_result(topic)
                res.update(self.pages[k])
                res["found"] = True
                return res
        return empty_result(topic)
