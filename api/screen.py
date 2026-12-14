"""GET /screen?name=<business name>

Without a key: direct name matches against the free US restricted lists (DoD 1260H, Section 889,
FCC Covered List, UFLPA Entity List, BIOSECURE), loaded from the daily free release and cached.

With TENSORUST_FEED_API_KEY: the full screen (OFAC, owned and controlled affiliates under the
OFAC 50 Percent Rule and BIS Affiliates Rule, US entities with UEI/EIN/LEI/CIK, and a
hit/review/clear decision).
"""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

FREE_LISTS = os.environ.get("FREE_LISTS_URL", "https://github.com/Mattbusel/us-restricted-parties/releases/latest/download/all.jsonl")
FEED = os.environ.get("TENSORUST_FEED_URL", "https://feed.tensorust.com")
UPGRADE = "https://tensorust.com/restricted-parties?channel=template-screening&utm_source=template-screening"
TTL = 3600

SUFFIXES = {"co", "company", "corp", "corporation", "inc", "incorporated", "ltd", "limited", "llc", "plc", "group",
            "holdings", "holding", "sa", "ag", "gmbh", "bv", "nv", "srl", "spa", "pte", "pty", "kk", "the", "and", "of",
            # generic descriptors that do not identify a company on their own
            "technology", "technologies", "tech", "communications", "communication", "digital", "international", "usa", "us",
            "americas", "operations", "networks", "network", "electronics", "systems"}

_cache: dict = {"at": 0.0, "records": []}


def tokens(name: str) -> list[str]:
    s = unicodedata.normalize("NFKD", str(name or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9一-鿿]+", " ", s)
    return [t for t in s.split() if t not in SUFFIXES]


def score(query: str, candidate: str) -> float:
    q, c = tokens(query), tokens(candidate)
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    a, b = set(q), set(c)
    inter = len(a & b)
    jaccard = inter / (len(a) + len(b) - inter)
    contained = 0.6 + 0.3 * (len(a) / len(b)) if inter == len(a) else 0.0
    return max(jaccard, contained)


def names(r: dict) -> list[str]:
    out = [r.get("NAME_ORG"), r.get("NAME_FULL")]
    out += [n.get("NAME_ORG") or n.get("NAME_FULL") for n in r.get("NAMES") or []]
    return [n for n in dict.fromkeys(out) if n]


def search(records: list[dict], query: str, threshold: float = 0.5, limit: int = 8) -> list[dict]:
    hits = []
    for r in records:
        best, matched = max(((score(query, n), n) for n in names(r)), default=(0.0, ""))
        if best >= threshold:
            hits.append({"score": round(best, 2), "name": r.get("NAME_ORG") or r.get("NAME_FULL"), "matched_name": matched,
                         "list": r.get("LIST_NAME"), "listed_on": r.get("LISTED_ON"), "source_url": r.get("SOURCE_URL")})
    hits.sort(key=lambda h: (-h["score"], h["name"]))
    return hits[:limit]


def load_free_lists() -> list[dict]:
    if _cache["records"] and time.time() - _cache["at"] < TTL:
        return _cache["records"]
    req = urllib.request.Request(FREE_LISTS, headers={"User-Agent": "sanctions-screening-service"})
    with urllib.request.urlopen(req, timeout=60) as r:
        records = [json.loads(line) for line in r.read().decode("utf-8").splitlines() if line.strip()]
    if not records:
        raise RuntimeError("free lists loaded empty; refusing to screen against nothing")
    _cache.update(at=time.time(), records=records)
    return records


def free_screen(name: str, records: list[dict]) -> dict:
    matches = search(records, name)
    decision = "hit" if any(m["score"] >= 0.9 for m in matches) else "review" if matches else "clear"
    return {"name": name, "mode": "free", "decision": decision, "matches": matches, "records_checked": len(records),
            "not_checked": ["OFAC SDN and non-SDN", "owned or controlled affiliates (OFAC 50 Percent Rule, BIS Affiliates Rule)",
                            "US subsidiaries and identifier matches (UEI, LEI, CIK)"],
            "full_screen": UPGRADE}


def full_screen(name: str, key: str, country: str | None = None) -> tuple[int, dict]:
    q = {"name": name}
    if country:
        q["country"] = country
    req = urllib.request.Request(f"{FEED}/v1/screen?{urllib.parse.urlencode(q)}", headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, {"mode": "full", **json.loads(r.read())}
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except ValueError:
            body = {}
        return e.code, {"mode": "full", "error": body.get("error") or f"screen API answered {e.code}"}


def handle(query: dict) -> tuple[int, dict]:
    name = (query.get("name") or [""])[0].strip()
    if not name or len(name) > 200:
        return 400, {"error": "pass ?name=<business name> (max 200 characters)"}
    key = os.environ.get("TENSORUST_FEED_API_KEY", "")
    if key:
        return full_screen(name, key, (query.get("country") or [None])[0])
    try:
        return 200, free_screen(name, load_free_lists())
    except Exception as e:  # the source is down and nothing is cached: fail closed
        return 503, {"error": f"lists unavailable: {e}", "decision": None}


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        u = urllib.parse.urlparse(self.path)
        if u.path.rstrip("/") in ("", "/api/screen") and not u.query:
            status, body = 200, {"service": "sanctions-screening-service", "usage": "/screen?name=Hikvision",
                                 "mode": "full" if os.environ.get("TENSORUST_FEED_API_KEY") else "free", "full_screen": UPGRADE}
        else:
            status, body = handle(urllib.parse.parse_qs(u.query))
        data = json.dumps(body, indent=1).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
