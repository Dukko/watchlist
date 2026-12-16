#!/usr/bin/env python3
"""Watchlist: one URL in, price alerts + Slickdeals matches out."""
from __future__ import annotations

import hashlib
import hmac
import html as html_lib
import json
import logging
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)

DATA_DIR = os.environ.get("DATA_DIR", "/data")
PORT = int(os.environ.get("PORT", "8792"))
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8792").rstrip("/")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "watchlist@example.com")
RESEND_FROM_NAME = os.environ.get("RESEND_FROM_NAME", "Watchlist")
NOTIFY_EMAILS = [x.strip() for x in os.environ.get("NOTIFY_EMAIL", "").split(",") if x.strip()]
SCRAPER_URL = os.environ.get("SCRAPER_URL", "").strip()
PRICE_CHECK_MINUTES = max(5, int(os.environ.get("PRICE_CHECK_MINUTES", "240")))
SLICK_CHECK_MINUTES = max(5, int(os.environ.get("SLICK_CHECK_MINUTES", "30")))
MIN_DROP_PERCENT = max(0.0, float(os.environ.get("MIN_DROP_PERCENT", "0")))
HTTP_TIMEOUT = int(os.environ.get("HTTP_TIMEOUT", "25"))
DB_PATH = os.path.join(DATA_DIR, "watchlist.db")

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BGO_API = "https://www.boardgameoracle.com/api/trpc"
SLICK_RSS = "https://slickdeals.net/newsearch.php"
STOP_WORDS = {
    "a", "an", "and", "the", "for", "of", "in", "on", "at", "to", "by", "or",
    "with", "from", "new", "edition", "board", "game", "games", "card", "cards",
    "expansion", "pack", "set", "plus", "series", "strategy", "2", "player",
    "players", "ages", "age", "includes", "edition", "pdf",
}
PRODUCT_TYPES = {"product", "individualproduct", "productgroup", "book", "videogame", "toy", "boardgame"}

log = logging.getLogger("watchlist")
_host_last_request: dict[str, float] = {}
_host_lock = threading.Lock()


def init_env_file() -> None:
    """Load a local .env for development; container env wins."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, ".env"), "/app/.env"):
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for raw in fh:
                    line = raw.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and k not in os.environ:
                        os.environ[k] = v
        except OSError:
            pass
        break


init_env_file()
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", RESEND_API_KEY)
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", RESEND_FROM_EMAIL)
RESEND_FROM_NAME = os.environ.get("RESEND_FROM_NAME", RESEND_FROM_NAME)
NOTIFY_EMAILS = [x.strip() for x in os.environ.get("NOTIFY_EMAIL", "").split(",") if x.strip()]
SCRAPER_URL = os.environ.get("SCRAPER_URL", SCRAPER_URL).strip()
BASE_URL = os.environ.get("BASE_URL", BASE_URL).rstrip("/")
MCP_TOKEN = os.environ.get("MCP_TOKEN", "").strip()
MCP_PUBLIC_HOST = os.environ.get("MCP_PUBLIC_HOST", "").strip().lower()
LOCAL_STORE_NAME = os.environ.get("LOCAL_STORE_NAME", "All Systems Go Games").strip()
LOCAL_STORE_BASE = os.environ.get("LOCAL_STORE_BASE", "https://allsystemsgo.games").strip().rstrip("/")
LOCAL_STORE_MATCH_PERCENT = max(0.0, float(os.environ.get("LOCAL_STORE_MATCH_PERCENT", "5")))
LOCAL_STORE_MATCH_ABS = max(0.0, float(os.environ.get("LOCAL_STORE_MATCH_ABS", "2")))
PRICE_CHECK_MINUTES = max(5, int(os.environ.get("PRICE_CHECK_MINUTES", str(PRICE_CHECK_MINUTES))))
SLICK_CHECK_MINUTES = max(5, int(os.environ.get("SLICK_CHECK_MINUTES", str(SLICK_CHECK_MINUTES))))
MIN_DROP_PERCENT = max(0.0, float(os.environ.get("MIN_DROP_PERCENT", str(MIN_DROP_PERCENT))))
HTTP_TIMEOUT = int(os.environ.get("HTTP_TIMEOUT", str(HTTP_TIMEOUT)))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS watches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                input_url TEXT NOT NULL,
                source TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                source_url TEXT NOT NULL,
                title TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'USD',
                target_price REAL,
                lowest_price REAL,
                last_price REAL,
                last_offers TEXT NOT NULL DEFAULT '[]',
                target_hit INTEGER NOT NULL DEFAULT 0,
                last_checked_at TEXT,
                last_error TEXT,
                slick_query TEXT,
                slick_terms TEXT NOT NULL DEFAULT '[]',
                last_slick_checked_at TEXT,
                created_at TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                UNIQUE(source, source_ref)
            );
            CREATE TABLE IF NOT EXISTS slick_seen (
                watch_id INTEGER NOT NULL REFERENCES watches(id) ON DELETE CASCADE,
                item_key TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                found_at TEXT NOT NULL,
                PRIMARY KEY (watch_id, item_key)
            );
            CREATE INDEX IF NOT EXISTS idx_watches_active ON watches(active);
            """
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(watches)").fetchall()}
        if "local_handle" not in cols:
            conn.execute("ALTER TABLE watches ADD COLUMN local_handle TEXT")


# ---------------------------------------------------------------------------
# HTTP / scraping helpers
# ---------------------------------------------------------------------------

def _polite_wait(url: str) -> None:
    host = urllib.parse.urlsplit(url).netloc.lower()
    with _host_lock:
        now = time.time()
        last = _host_last_request.get(host, 0.0)
        wait = 1.0 - (now - last)
        if wait > 0:
            time.sleep(wait)
        _host_last_request[host] = time.time()


def http_get(
    url: str,
    *,
    accept: str = HEADERS["Accept"],
    timeout: int = HTTP_TIMEOUT,
    retries: int = 1,
) -> tuple[str, int]:
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            _polite_wait(url)
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": accept,
                    "Accept-Language": HEADERS["Accept-Language"],
                },
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, "replace"), resp.status
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 502, 503, 504) and attempt < retries:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    raise last_err or RuntimeError("request failed")


def fetch_via_scraper(url: str) -> str:
    if not SCRAPER_URL:
        raise RuntimeError("No browser scraper configured")
    params = {
        "url": url,
        "sleep": "1500",
        "full-content": "true",
        "wait-until": "domcontentloaded",
        "timeout": "40000",
    }
    sep = "&" if "?" in SCRAPER_URL else "?"
    text, _ = http_get(SCRAPER_URL + sep + urllib.parse.urlencode(params), timeout=60)
    data = json.loads(text)
    content = data.get("fullContent") or ""
    if not content:
        raise RuntimeError("Browser scraper returned no content")
    return content


def looks_blocked(html: str) -> bool:
    low = html.lower()
    if len(html) < 8000 and any(x in low for x in ("captcha", "robot check", "validate captcha", "verify you are human", "awswaf", "challenge-platform")):
        return True
    return False


def fetch_page_html(url: str) -> str:
    direct_error: Exception | None = None
    try:
        html, _ = http_get(url)
        if not looks_blocked(html):
            return html
        direct_error = RuntimeError("Page looks like a bot challenge")
    except Exception as exc:
        direct_error = exc
    if SCRAPER_URL:
        try:
            return fetch_via_scraper(url)
        except Exception as scraper_exc:
            raise RuntimeError(f"Fetch failed ({direct_error}); browser fallback failed ({scraper_exc})") from scraper_exc
    raise RuntimeError(f"Fetch failed: {direct_error}")


# ---------------------------------------------------------------------------
# Metadata / offer parsing
# ---------------------------------------------------------------------------

class HeadParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").strip().lower()
            content = attrs.get("content")
            if key and content is not None and key not in self.meta:
                self.meta[key] = content

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def clean_title(raw: str | None) -> str:
    s = html_lib.unescape(raw or "").strip()
    if not s:
        return ""
    s = re.sub(r"^(?:Amazon\.[a-z.]+|Amazon)\s*:\s*", "", s, flags=re.I)
    # Most store titles put the product first, before a pipe or spaced dash.
    for sep in (" | ", " – ", " — ", " - ", " : "):
        if sep in s:
            first = s.split(sep, 1)[0].strip()
            if len(first) >= 2:
                s = first
    return re.sub(r"\s+", " ", s).strip()[:160]


def iter_json_objects(obj):
    if isinstance(obj, list):
        for x in obj:
            yield from iter_json_objects(x)
    elif isinstance(obj, dict):
        yield obj
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from iter_json_objects(v)


def find_products(obj):
    if isinstance(obj, list):
        for x in obj:
            yield from find_products(x)
    elif isinstance(obj, dict):
        typ = obj.get("@type")
        types = {str(t).lower() for t in (typ if isinstance(typ, list) else [typ]) if t}
        if types & PRODUCT_TYPES or ("offers" in obj and ("name" in obj or types)):
            yield obj
        if "@graph" in obj:
            yield from find_products(obj["@graph"])


def parse_price(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    if isinstance(value, str):
        m = re.search(r"[\d,]+(?:\.\d+)?", value.replace(",", ""))
        if m:
            try:
                v = float(m.group(0))
                return v if v > 0 else None
            except ValueError:
                return None
    return None


def normalize_availability(value) -> str:
    s = str(value or "").strip().lower()
    if not s:
        return "in_stock"
    if any(x in s for x in ("outofstock", "out_of_stock", "out of stock", "soldout", "sold out", "unavailable", "discontinued")):
        return "out_of_stock"
    if any(x in s for x in ("preorder", "pre_order", "pre-order")):
        return "preorder"
    if any(x in s for x in ("instock", "in_stock", "in stock", "onlineonly", "available")):
        return "in_stock"
    return "unknown"


def availability_ok(avail: str) -> bool:
    return avail != "out_of_stock"


def extract_jsonld_offers(html: str, default_store: str, page_url: str) -> tuple[list[dict], str | None]:
    offers: list[dict] = []
    json_title: str | None = None
    blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.I | re.S,
    )
    for block in blocks:
        try:
            data = json.loads(block.strip())
        except Exception:
            continue
        for node in iter_json_objects(data):
            typ = node.get("@type")
            types = {str(t).lower() for t in (typ if isinstance(typ, list) else [typ]) if t}
            if types & PRODUCT_TYPES and isinstance(node.get("name"), str) and not json_title:
                candidate = clean_title(node["name"])
                if candidate:
                    json_title = candidate
        for product in find_products(data):
            pname = product.get("name") if isinstance(product.get("name"), str) else None
            if pname and not json_title:
                json_title = clean_title(pname)
            offer_node = product.get("offers")
            if offer_node is None and ("price" in product or "lowPrice" in product):
                offer_node = product
            if offer_node is None:
                continue
            nodes = offer_node if isinstance(offer_node, list) else [offer_node]
            for offer in nodes:
                if not isinstance(offer, dict):
                    continue
                price = parse_price(offer.get("price") or offer.get("lowPrice"))
                if price is None:
                    continue
                seller = offer.get("seller")
                store = default_store
                if isinstance(seller, dict) and seller.get("name"):
                    store = str(seller["name"])
                elif isinstance(seller, str) and seller:
                    store = seller
                url = offer.get("url") if isinstance(offer.get("url"), str) else page_url
                offers.append({
                    "store": store[:100],
                    "price": price,
                    "currency": str(offer.get("priceCurrency") or offer.get("currency") or "USD").upper(),
                    "availability": normalize_availability(offer.get("availability")),
                    "shipping": None,
                    "url": url or page_url,
                })
    return offers, json_title


def extract_metadata(html: str, url: str) -> dict:
    parser = HeadParser()
    try:
        parser.feed(html)
    except Exception:
        pass
    meta = parser.meta
    domain = urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")
    offers, json_title = extract_jsonld_offers(html, domain, url)
    if not offers:
        price = parse_price(meta.get("og:price:amount") or meta.get("product:price:amount") or meta.get("twitter:data1") or meta.get("price"))
        if price:
            availability = normalize_availability(meta.get("product:availability") or meta.get("og:availability"))
            offers.append({
                "store": domain,
                "price": price,
                "currency": str(meta.get("og:price:currency") or meta.get("product:price:currency") or "USD").upper(),
                "availability": availability,
                "shipping": None,
                "url": url,
            })
    title = json_title or clean_title(meta.get("og:title") or meta.get("twitter:title") or parser.title)
    canonical = meta.get("og:url") or meta.get("canonical") or url
    return {"title": title, "offers": offers, "canonical": canonical}


# ---------------------------------------------------------------------------
# Board Game Oracle
# ---------------------------------------------------------------------------

def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def normalized_title(text: str) -> str:
    return " ".join(tokenize(clean_title(text)))


def bgo_rpc(method: str, payload: dict) -> dict:
    url = f"{BGO_API}/{method}?input={urllib.parse.quote(json.dumps(payload, separators=(',', ':')))}"
    text, _ = http_get(url, accept="application/json", timeout=25, retries=2)
    data = json.loads(text)
    return data.get("result", {}).get("data", {})


def bgo_search(title: str) -> dict | None:
    query = clean_title(title)
    if not query:
        return None
    data = bgo_rpc("boardgame.list", {"region": "us", "q": query})
    items = data.get("items") or []
    q_tokens = set(tokenize(query))
    if not q_tokens:
        return None
    best: tuple[float, dict] | None = None
    for item in items[:5]:
        if not isinstance(item, dict) or not item.get("key"):
            continue
        bgo_tokens = set(tokenize(str(item.get("title") or "")))
        if not bgo_tokens:
            continue
        overlap = len(q_tokens & bgo_tokens)
        if overlap == 0:
            continue
        containment = overlap / len(bgo_tokens)
        coverage = overlap / len(q_tokens)
        # Long Amazon titles bury a short game name; BGO tokens all being in the
        # product title is the strong signal, coverage only breaks ties.
        score = containment + 0.05 * coverage
        if normalized_title(str(item.get("title") or "")) == normalized_title(query):
            score = 1.1
        if score >= 0.8 and containment >= 0.8:
            if best is None or score > best[0]:
                best = (score, item)
    return best[1] if best else None


def bgo_offers(key: str) -> list[dict]:
    data = bgo_rpc("price.list", {"key": key, "region": "us"})
    offers = []
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        price = parse_price(item.get("price"))
        if price is None:
            continue
        merchant = item.get("merchant") if isinstance(item.get("merchant"), dict) else {}
        shipping_obj = merchant.get("shipping") if isinstance(merchant.get("shipping"), dict) else {}
        offer_id = str(item.get("id") or "").strip()
        buy_url = (
            "https://jump.boardgameoracle.com/price-search?"
            + urllib.parse.urlencode({"pid": offer_id, "r": "us"})
            if offer_id
            else None
        )
        offers.append({
            "store": str(merchant.get("name") or item.get("merchantSlug") or "Unknown store")[:100],
            "price": price,
            "currency": str(item.get("currency") or "USD").upper(),
            "availability": normalize_availability(item.get("availability")),
            "shipping": shipping_obj.get("short") or shipping_obj.get("tooltip"),
            "url": buy_url,
        })
    return sort_offers(offers)


def bgo_url(item: dict) -> str:
    key = item.get("key") or ""
    slug = item.get("slug") or "game"
    return f"https://www.boardgameoracle.com/boardgame/price/{key}/{slug}"


# ---------------------------------------------------------------------------
# Local store (Shopify, e.g. All Systems Go Games)
# ---------------------------------------------------------------------------

def unwrap_json_response(text: str):
    """The browser scraper wraps JSON in <html><body><pre>...</pre>."""
    m = re.search(r"<pre[^>]*>(.*?)</pre>", text, flags=re.I | re.S)
    raw = html_lib.unescape(m.group(1)) if m else text
    return json.loads(raw)


def local_fetch_product(handle: str) -> dict | None:
    if not LOCAL_STORE_BASE or not handle:
        return None
    url = f"{LOCAL_STORE_BASE}/products/{urllib.parse.quote(handle)}.js"
    try:
        text = fetch_via_scraper(url)
        data = unwrap_json_response(text)
        if isinstance(data, dict) and data.get("title") and isinstance(data.get("variants"), list):
            return data
    except Exception as exc:
        log.debug("Local store product lookup failed for %s: %s", handle, exc)
    return None


def local_suggest_products(query: str) -> list[dict]:
    if not LOCAL_STORE_BASE or not query:
        return []
    params = {
        "q": query,
        "resources[type]": "product",
        "resources[limit]": "10",
    }
    url = f"{LOCAL_STORE_BASE}/search/suggest.json?{urllib.parse.urlencode(params)}"
    try:
        text = fetch_via_scraper(url)
        data = unwrap_json_response(text)
        products = data.get("resources", {}).get("results", {}).get("products", [])
        return products if isinstance(products, list) else []
    except Exception as exc:
        log.debug("Local store search failed for %s: %s", query, exc)
        return []


def local_offer_from_product(data: dict, handle: str) -> dict | None:
    variants = data.get("variants") or []
    usable = []
    in_stock_prices = []
    for v in variants:
        if not isinstance(v, dict):
            continue
        raw_price = v.get("price")
        try:
            if isinstance(raw_price, (int, float)):
                # Shopify .js endpoint reports cents.
                price = float(raw_price) / 100.0
            else:
                price = parse_price(raw_price)
        except Exception:
            price = None
        if not price:
            continue
        usable.append(price)
        if v.get("available"):
            in_stock_prices.append(price)
    if not usable:
        return None
    price = min(in_stock_prices) if in_stock_prices else min(usable)
    return {
        "store": LOCAL_STORE_NAME,
        "price": price,
        "currency": "USD",
        "availability": "in_stock" if in_stock_prices else "out_of_stock",
        "shipping": None,
        "url": f"{LOCAL_STORE_BASE}/products/{handle}",
        "local": True,
    }


def local_offer_from_suggest(data: dict, handle: str) -> dict | None:
    price = parse_price(data.get("price") or data.get("price_min"))
    if not price:
        return None
    return {
        "store": LOCAL_STORE_NAME,
        "price": price,
        "currency": "USD",
        "availability": "in_stock" if data.get("available") else "out_of_stock",
        "shipping": None,
        "url": f"{LOCAL_STORE_BASE}/products/{handle}",
        "local": True,
    }


def local_handle_candidates(title: str, source_url: str | None) -> list[str]:
    candidates: list[str] = []
    if source_url:
        path = urllib.parse.urlsplit(source_url).path.rstrip("/")
        slug = path.rsplit("/", 1)[-1] if path else ""
        if slug:
            candidates.append(slug)
    cleaned = clean_title(title)
    candidates.append("-".join(tokenize(cleaned)))
    base = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
    candidates.append("-".join(tokenize(base)))
    out = []
    for c in candidates:
        if c and c not in out:
            out.append(c)
    return out


def local_lookup(title: str, source_url: str | None, cached_handle: str | None = None, watch_id: int | None = None) -> tuple[dict | None, str | None]:
    if not LOCAL_STORE_BASE:
        return None, cached_handle
    target = normalized_title(title)
    handles = []
    if cached_handle:
        handles.append(cached_handle)
    handles.extend(h for h in local_handle_candidates(title, source_url) if h not in handles)
    found_handle = None
    offer = None
    for handle in handles:
        data = local_fetch_product(handle)
        if data and normalized_title(str(data.get("title") or "")) == target:
            offer = local_offer_from_product(data, handle)
            if offer is not None:
                found_handle = handle
                break
    if offer is None:
        queries = [clean_title(title)]
        base = re.sub(r"\s*\([^)]*\)", "", clean_title(title)).strip()
        if base and base not in queries:
            queries.append(base)
        for query in queries:
            for p in local_suggest_products(query):
                if not isinstance(p, dict):
                    continue
                if normalized_title(str(p.get("title") or "")) != target:
                    continue
                handle = str(p.get("handle") or "")
                if not handle:
                    continue
                offer = local_offer_from_suggest(p, handle)
                if offer is not None:
                    found_handle = handle
                    break
            if offer is not None:
                break
    if watch_id is not None and found_handle and found_handle != (cached_handle or None):
        with db() as conn:
            conn.execute("UPDATE watches SET local_handle=? WHERE id=?", (found_handle, watch_id))
    return offer, found_handle


def local_is_close(local_price: float, best_other_price: float) -> bool:
    if local_price is None or best_other_price is None:
        return False
    if local_price <= best_other_price + 0.005:
        return True
    tolerance = max(LOCAL_STORE_MATCH_ABS, best_other_price * LOCAL_STORE_MATCH_PERCENT / 100.0)
    return (local_price - best_other_price) <= tolerance + 0.005


def local_match_state(offers: list[dict]) -> tuple[dict | None, bool, float | None]:
    local = next((o for o in offers if o.get("local") or o.get("store") == LOCAL_STORE_NAME), None)
    if not local or not availability_ok(local.get("availability", "in_stock")):
        return local, False, None
    local_price = parse_price(local.get("price"))
    if not local_price:
        return local, False, None
    other_offers = [o for o in offers if not (o.get("local") or o.get("store") == LOCAL_STORE_NAME)]
    best_other, _ = current_lowest(other_offers)
    if best_other is None:
        return local, True, None
    return local, local_is_close(float(local_price), float(best_other)), float(best_other)


# ---------------------------------------------------------------------------
# Slickdeals
# ---------------------------------------------------------------------------

def slick_terms(title: str) -> list[str]:
    words = tokenize(clean_title(title))
    out: list[str] = []
    for w in words:
        if len(w) < 2 and not w.isdigit():
            continue
        if w in STOP_WORDS:
            continue
        if w not in out:
            out.append(w)
    return out[:6]


def slick_query(terms: list[str]) -> str:
    return " ".join(terms[:4])


def slick_title_matches(title: str, terms: list[str]) -> bool:
    if not terms:
        return False
    words = set(tokenize(title))
    low = title.lower()
    hits = sum(1 for t in terms if t in words or (len(t) > 3 and t in low))
    if len(terms) == 1:
        return hits >= 1
    if len(terms) == 2:
        return hits >= 2
    return hits >= max(2, (len(terms) + 1) // 2)


def slick_fetch(terms: list[str]) -> list[dict]:
    if not terms:
        return []
    params = {
        "mode": "frontpage",
        "searcharea": "deals",
        "searchin": "first",
        "q": slick_query(terms),
        "rss": "1",
    }
    url = SLICK_RSS + "?" + urllib.parse.urlencode(params)
    text, _ = http_get(url, accept="application/rss+xml,application/xml,text/xml,*/*")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise RuntimeError(f"Slickdeals returned invalid RSS: {exc}") from exc
    results = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or item.findtext("guid") or "").strip()
        if not title or not link or not slick_title_matches(title, terms):
            continue
        key = hashlib.sha1(link.encode("utf-8")).hexdigest()[:24]
        results.append({"key": key, "title": title, "url": link})
    return results


# ---------------------------------------------------------------------------
# Pricing logic
# ---------------------------------------------------------------------------

def sort_offers(offers: list[dict]) -> list[dict]:
    return sorted(offers, key=lambda o: (0 if availability_ok(o.get("availability", "in_stock")) else 1, float(o.get("price") or 0)))


def current_lowest(offers: list[dict]) -> tuple[float | None, dict | None]:
    usable = [o for o in offers if parse_price(o.get("price")) and availability_ok(o.get("availability", "in_stock"))]
    if not usable:
        return None, None
    best = min(usable, key=lambda o: float(o["price"]))
    return float(best["price"]), best


def refresh_price(watch_id: int, *, raise_errors: bool = False) -> dict | None:
    now = iso_now()
    with db() as conn:
        row = conn.execute("SELECT * FROM watches WHERE id = ?", (watch_id,)).fetchone()
        if row is None:
            return None
        watch = dict(row)
    try:
        if watch["source"] == "boardgameoracle":
            offers = bgo_offers(watch["source_ref"])
            local_offer, _lh = local_lookup(
                watch["title"], watch.get("source_url"), watch.get("local_handle"), watch_id=watch_id
            )
            if local_offer:
                offers = sort_offers(list(offers) + [local_offer])
        else:
            html = fetch_page_html(watch["source_url"])
            meta = extract_metadata(html, watch["source_url"])
            offers = sort_offers(meta["offers"])
        if not offers:
            raise RuntimeError("No price found")
        current, best_offer = current_lowest(offers)
        old_last = watch["last_price"]
        old_lowest = watch["lowest_price"]
        old_target_hit = bool(watch["target_hit"])
        old_offers = json.loads(watch.get("last_offers") or "[]")
        target_price = watch["target_price"]

        new_low = False
        if current is not None and old_lowest is not None and current < old_lowest - 0.005:
            if MIN_DROP_PERCENT > 0 and old_lowest > 0:
                pct = (old_lowest - current) / old_lowest * 100.0
                new_low = pct >= MIN_DROP_PERCENT
            else:
                new_low = True
        elif current is not None and old_lowest is None:
            new_low = old_last is not None

        new_lowest = old_lowest
        if current is not None and (new_lowest is None or current < new_lowest):
            new_lowest = current

        target_now = target_price is not None and current is not None and current <= float(target_price) + 1e-9
        target_crossed = target_now and not old_target_hit
        back_in_stock = current is not None and old_last is None

        reason = None
        if back_in_stock:
            reason = "back_in_stock"
        elif new_low:
            reason = "drop"
        elif target_crossed:
            reason = "target"
        old_local, old_local_match, old_other = local_match_state(old_offers)
        new_local, new_local_match, new_other = local_match_state(offers)
        local_new_alert = bool(
            new_local_match
            and new_local
            and (
                not old_local_match
                or old_local is None
                or abs(float(old_local.get("price") or 0) - float(new_local.get("price") or 0)) > 0.005
            )
        )
        if reason is None and local_new_alert:
            reason = "local_match"

        with db() as conn:
            conn.execute(
                """UPDATE watches SET last_price=?, lowest_price=?, last_offers=?, target_hit=?,
                   last_checked_at=?, last_error=NULL WHERE id=?""",
                (
                    current,
                    new_lowest,
                    json.dumps(offers),
                    1 if target_now else 0,
                    now,
                    watch_id,
                ),
            )
        if not reason:
            return None
        return {
            "reason": reason,
            "old_price": old_last,
            "new_price": current,
            "old_lowest": old_lowest,
            "best_offer": best_offer,
            "offers": offers,
            "target_price": target_price,
            "local_match": local_new_alert,
            "local_offer": new_local,
            "best_other_price": new_other,
        }
    except Exception as exc:
        with db() as conn:
            conn.execute(
                "UPDATE watches SET last_checked_at=?, last_error=? WHERE id=?",
                (now, str(exc)[:500], watch_id),
            )
        log.warning("Price check failed for watch %s: %s", watch_id, exc)
        if raise_errors:
            raise
        return None


def refresh_slick(watch_id: int, *, initial: bool = False, raise_errors: bool = False) -> list[dict]:
    now = iso_now()
    with db() as conn:
        row = conn.execute("SELECT * FROM watches WHERE id = ?", (watch_id,)).fetchone()
        if row is None:
            return []
        watch = dict(row)
    terms = json.loads(watch["slick_terms"] or "[]")
    if not terms:
        terms = slick_terms(watch["title"])
    try:
        items = slick_fetch(terms)
    except Exception as exc:
        with db() as conn:
            conn.execute("UPDATE watches SET last_slick_checked_at=? WHERE id=?", (now, watch_id))
        log.warning("Slickdeals check failed for watch %s: %s", watch_id, exc)
        if raise_errors:
            raise
        return []
    new_items = []
    with db() as conn:
        for item in items:
            exists = conn.execute(
                "SELECT 1 FROM slick_seen WHERE watch_id=? AND item_key=?",
                (watch_id, item["key"]),
            ).fetchone()
            if exists:
                continue
            conn.execute(
                "INSERT OR IGNORE INTO slick_seen(watch_id, item_key, title, url, found_at) VALUES (?,?,?,?,?)",
                (watch_id, item["key"], item["title"], item["url"], now),
            )
            new_items.append(item)
        conn.execute("UPDATE watches SET last_slick_checked_at=? WHERE id=?", (now, watch_id))
    if initial:
        return new_items[:5]
    return new_items


def find_duplicate(source: str, source_ref: str) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM watches WHERE source=? AND source_ref=?",
            (source, source_ref),
        ).fetchone()
        return dict(row) if row else None


def normalize_url(url: str) -> str:
    p = urllib.parse.urlsplit(url.strip())
    netloc = p.netloc.lower()
    host = netloc.removeprefix("www.")
    path = re.sub(r"/+", "/", p.path).rstrip("/") or "/"
    if "amazon." in host:
        m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", path, flags=re.I)
        if m:
            return f"https://{netloc}/dp/{m.group(1).upper()}"
    q = []
    for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True):
        kl = k.lower()
        if kl.startswith("utm_") or kl in {"gclid", "fbclid", "ref", "tag", "smid", "th", "psc", "linkcode", "ascsubtag", "channelid", "plpredirect", "lv"}:
            continue
        q.append((k, v))
    query = urllib.parse.urlencode(q)
    return urllib.parse.urlunsplit(("https", netloc, path, query, ""))


def add_watch(url: str, target_price: float | None = None, forced_bgo_item: dict | None = None) -> dict:
    url = (url or "").strip()
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.netloc:
        raise ValueError("Enter a full product URL starting with http:// or https://")
    if target_price is not None and (target_price != target_price or target_price <= 0):
        raise ValueError("Target price must be a positive number")

    meta: dict = {}
    raw_title = ""
    if forced_bgo_item is not None:
        bgo_item = forced_bgo_item
    else:
        html = fetch_page_html(url)
        meta = extract_metadata(html, url)
        raw_title = meta["title"]
        if not raw_title:
            raise ValueError("Could not read a product title from that page")
        bgo_item = None
        try:
            bgo_item = bgo_search(raw_title)
        except Exception as exc:
            log.warning("Board Game Oracle lookup failed for %s: %s", url, exc)

    if bgo_item is not None:
        source = "boardgameoracle"
        ref = str(bgo_item["key"])
        source_url = bgo_url(bgo_item)
        title = clean_title(str(bgo_item.get("title") or raw_title))
        offers = bgo_offers(ref)
        if not offers:
            raise ValueError("Board Game Oracle matched this game but returned no store offers yet")
        currency = offers[0].get("currency") or "USD"
    else:
        source = "direct"
        canonical = meta.get("canonical") or url
        if not urllib.parse.urlsplit(canonical).netloc:
            canonical = url
        ref = normalize_url(canonical)
        source_url = url
        title = raw_title
        offers = sort_offers(meta["offers"])
        if not offers:
            raise ValueError("No Board Game Oracle match and no product price could be read from this page")
        currency = offers[0].get("currency") or "USD"

    if find_duplicate(source, ref):
        raise ValueError("That product is already on your watchlist")

    local_handle = None
    if source == "boardgameoracle":
        local_offer, local_handle = local_lookup(title, source_url, None, None)
        if local_offer:
            offers = sort_offers(offers + [local_offer])

    current, _best = current_lowest(offers)
    terms = slick_terms(title)
    query = slick_query(terms)
    now = iso_now()
    target_hit = bool(target_price is not None and current is not None and current <= target_price + 1e-9)
    with db() as conn:
        cur = conn.execute(
            """INSERT INTO watches
               (input_url, source, source_ref, source_url, title, currency, target_price,
                lowest_price, last_price, last_offers, target_hit, last_checked_at,
                slick_query, slick_terms, last_slick_checked_at, created_at, local_handle)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                url, source, ref, source_url, title, currency, target_price,
                current, current, json.dumps(offers), 1 if target_hit else 0, now,
                query, json.dumps(terms), None, now, local_handle,
            ),
        )
        watch_id = int(cur.lastrowid)
    deals = refresh_slick(watch_id, initial=True)
    with db() as conn:
        row = conn.execute("SELECT * FROM watches WHERE id=?", (watch_id,)).fetchone()
    watch = dict(row)
    send_initial_email(watch, offers, current, deals)
    return watch


def delete_watch(watch_id: int) -> None:
    with db() as conn:
        conn.execute("DELETE FROM watches WHERE id=?", (watch_id,))


def get_watch(watch_id: int) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM watches WHERE id=?", (watch_id,)).fetchone()
        return dict(row) if row else None


def list_watches() -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM watches WHERE active=1 ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def watch_summary(watch: dict, *, include_offers: bool = False) -> dict:
    offers = json.loads(watch.get("last_offers") or "[]")
    available = [o for o in sort_offers(offers) if availability_ok(o.get("availability", "in_stock")) and parse_price(o.get("price"))]
    best = available[0] if available else None
    source_link = watch.get("source_url") or watch.get("input_url")
    buy_url = (best or {}).get("url") or source_link
    out = {
        "id": watch["id"],
        "title": watch["title"],
        "source": watch["source"],
        "url": source_link,
        "current_price": watch.get("last_price"),
        "currency": watch.get("currency") or "USD",
        "lowest_price": watch.get("lowest_price"),
        "target_price": watch.get("target_price"),
        "target_hit": bool(watch.get("target_hit")),
        "best_store": best.get("store") if best else None,
        "buy_url": buy_url,
        "last_checked_at": watch.get("last_checked_at"),
        "last_error": watch.get("last_error"),
        "slick_query": watch.get("slick_query"),
        "offers_count": len(offers),
    }
    local_offer, local_close, local_best_other = local_match_state(offers)
    if local_offer:
        out["local_offer"] = {
            "store": local_offer.get("store"),
            "price": local_offer.get("price"),
            "availability": local_offer.get("availability"),
            "url": local_offer.get("url"),
            "close_to_best": local_close,
            "best_other_price": local_best_other,
        }
    if include_offers:
        out["offers"] = offers
    return out


def check_watch_now(watch_id: int) -> tuple[dict, dict | None, list[dict]]:
    watch = get_watch(watch_id)
    if not watch:
        raise ValueError("Watch not found")
    event = refresh_price(watch_id, raise_errors=True)
    deals = refresh_slick(watch_id)
    fresh = get_watch(watch_id) or watch
    if event or deals:
        send_update_email(fresh, event, deals)
    return fresh, event, deals


# ---------------------------------------------------------------------------
# MCP (Streamable HTTP, JSON-RPC 2.0)
# ---------------------------------------------------------------------------

MCP_PROTOCOL_VERSION = "2025-03-26"

MCP_TOOLS = [
    {
        "name": "watchlist_add",
        "description": (
            "Add a product URL to the Watchlist. Board game and Amazon board game URLs route "
            "through Board Game Oracle (Amazon plus 20+ board game shops); other store URLs use "
            "direct price parsing. Sends a confirmation email and returns the new watch."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full product page URL"},
                "target_price": {"type": "number", "description": "Optional alert target price in USD"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "watchlist_list",
        "description": "List watched products with current lowest price, best store, buy-now link, target, and last check.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_offers": {"type": "boolean", "description": "Include all store offers for each product"},
            },
        },
    },
    {
        "name": "watchlist_check",
        "description": "Refresh a watched product's price and Slickdeals matches now, sending an alert email if something changed.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Watch id from watchlist_list"}},
            "required": ["id"],
        },
    },
    {
        "name": "watchlist_remove",
        "description": "Remove a product from the Watchlist by id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Watch id from watchlist_list"}},
            "required": ["id"],
        },
    },
]


def mcp_tool_result(data, *, is_error: bool = False) -> dict:
    text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False)
    result = {"content": [{"type": "text", "text": text}], "isError": is_error}
    if not is_error and isinstance(data, dict):
        result["structuredContent"] = data
    return result


def mcp_call_tool(name: str, args: dict) -> dict:
    if name == "watchlist_add":
        url = str(args.get("url") or "").strip()
        raw_target = args.get("target_price")
        target = None
        if raw_target is not None and raw_target != "":
            try:
                target = float(raw_target)
            except (TypeError, ValueError) as exc:
                raise ValueError("target_price must be a number") from exc
        watch = add_watch(url, target)
        return watch_summary(watch, include_offers=True)
    if name == "watchlist_list":
        include = bool(args.get("include_offers"))
        return {"watches": [watch_summary(w, include_offers=include) for w in list_watches()]}
    if name == "watchlist_check":
        try:
            watch_id = int(args.get("id"))
        except (TypeError, ValueError) as exc:
            raise ValueError("id must be an integer") from exc
        fresh, event, deals = check_watch_now(watch_id)
        return {
            "watch": watch_summary(fresh, include_offers=True),
            "price_event": event,
            "new_slickdeals": deals,
        }
    if name == "watchlist_remove":
        try:
            watch_id = int(args.get("id"))
        except (TypeError, ValueError) as exc:
            raise ValueError("id must be an integer") from exc
        watch = get_watch(watch_id)
        if not watch:
            raise ValueError("Watch not found")
        delete_watch(watch_id)
        return {"removed": True, "id": watch_id, "title": watch["title"]}
    raise ValueError(f"Unknown tool: {name}")


def mcp_dispatch(message) -> dict | None:
    if isinstance(message, list):
        out = []
        for item in message:
            res = mcp_dispatch(item)
            if res is not None:
                out.append(res)
        return out or None
    if not isinstance(message, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    mid = message.get("id")
    method = message.get("method")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        params = {}
    if isinstance(method, str) and method.startswith("notifications/"):
        return None
    try:
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if isinstance(requested, str) and requested else MCP_PROTOCOL_VERSION
            result = {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "watchlist", "version": "1.0.0"},
                "instructions": "Manage price watches. Add a product URL with watchlist_add; targets are optional. Alerts arrive by email.",
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": MCP_TOOLS}
        elif method == "tools/call":
            name = str(params.get("name") or "")
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                args = {}
            try:
                result = mcp_tool_result(mcp_call_tool(name, args))
            except Exception as exc:
                result = mcp_tool_result(f"Error: {exc}", is_error=True)
        elif method == "resources/list":
            result = {"resources": []}
        elif method == "prompts/list":
            result = {"prompts": []}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    except Exception as exc:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(exc)}}


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

def money(price: float | None, currency: str = "USD") -> str:
    if price is None:
        return "n/a"
    symbol = "$" if (currency or "USD").upper() == "USD" else f"{currency} "
    return f"{symbol}{float(price):,.2f}"


def offer_lines(offers: list[dict], limit: int = 12) -> list[str]:
    lines = []
    for o in sort_offers(offers)[:limit]:
        ship = f" ({o['shipping']})" if o.get("shipping") else ""
        avail = "" if availability_ok(o.get("availability", "in_stock")) else " [out of stock]"
        lines.append(f"{o.get('store') or 'Store'} {money(o.get('price'), o.get('currency') or 'USD')}{ship}{avail}")
    if len(offers) > limit:
        lines.append(f"...and {len(offers) - limit} more")
    return lines


def send_email(subject: str, html_body: str, text_body: str) -> bool:
    if not RESEND_API_KEY or not NOTIFY_EMAILS:
        log.warning("Email not sent (RESEND_API_KEY or NOTIFY_EMAIL missing): %s", subject)
        return False
    payload = {
        "from": f"{RESEND_FROM_NAME} <{RESEND_FROM_EMAIL}>",
        "to": NOTIFY_EMAILS,
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "watchlist/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = resp.read().decode("utf-8", "replace")
        log.info("Email sent: %s (%s)", subject, body[:120])
        return True
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        log.error("Resend HTTP %s for %s: %s", exc.code, subject, body)
    except Exception as exc:
        log.error("Resend error for %s: %s", subject, exc)
    return False


def wrap_email(title: str, intro: str, watch: dict, offers: list[dict], current: float | None, deals: list[dict] | None = None, extra_lines: list[str] | None = None) -> tuple[str, str]:
    link = watch.get("source_url") or watch.get("input_url") or BASE_URL
    best_offer = sort_offers(offers)[0] if offers else None
    buy_url = (best_offer or {}).get("url") or link
    local_offer, local_close, local_best_other = local_match_state(offers)
    local_html = ""
    local_text = ""
    if local_offer:
        local_price = parse_price(local_offer.get("price"))
        local_url = str(local_offer.get("url") or "")
        if availability_ok(local_offer.get("availability", "in_stock")) and local_price:
            tag = ""
            if local_close:
                if local_best_other is None or float(local_price) <= float(local_best_other) + 0.005:
                    tag = ", price match or better than best"
                else:
                    tag = f", close to best {money(local_best_other)}"
            local_html = f"<br><strong>Local store ({html_lib.escape(LOCAL_STORE_NAME)}):</strong> {html_lib.escape(money(local_price))} in stock{html_lib.escape(tag)}"
            if local_url:
                local_html += f' <a href="{html_lib.escape(local_url)}">Buy local</a>'
            local_text = f"Local store ({LOCAL_STORE_NAME}): {money(local_price)} in stock{tag}" + (f" - {local_url}" if local_url else "")
        else:
            local_html = f"<br><strong>Local store ({html_lib.escape(LOCAL_STORE_NAME)}):</strong> out of stock"
            local_text = f"Local store ({LOCAL_STORE_NAME}): out of stock"
    esc = html_lib.escape
    text_parts = [f"{title}", "", intro]
    if extra_lines:
        text_parts.extend(extra_lines)
    text_parts.append("")
    text_parts.append(f"Current lowest: {money(current, watch.get('currency') or 'USD')}")
    if current is not None:
        text_parts.append(f"Buy now: {buy_url}")
    if local_text:
        text_parts.append(local_text)
    if watch.get("target_price") is not None:
        text_parts.append(f"Target price: {money(watch['target_price'], watch.get('currency') or 'USD')}")
    text_parts.append("")
    for line in offer_lines(offers):
        text_parts.append(f"  {line}")
    if deals:
        text_parts.append("")
        text_parts.append("Slickdeals matches:")
        for d in deals:
            text_parts.append(f"  {d['title']} - {d['url']}")
    text_parts.append("")
    text_parts.append(f"View offers: {link}")
    text_parts.append(f"Manage watchlist: {BASE_URL}/")

    rows_list = []
    for o in sort_offers(offers)[:12]:
        ship = str(o.get("shipping") or "")
        sold_out = "" if availability_ok(o.get("availability", "in_stock")) else " out of stock"
        store_name = str(o.get("store") or "Store") + (" (local)" if o.get("local") else "")
        buy = ""
        if availability_ok(o.get("availability", "in_stock")) and o.get("url"):
            buy = f"<a href=\"{esc(str(o['url']))}\">Buy</a>"
        rows_list.append(
            f"<tr><td style='padding:4px 10px 4px 0'>{esc(store_name)}</td>"
            f"<td style='padding:4px 10px 4px 0'><strong>{esc(money(o.get('price'), o.get('currency') or 'USD'))}</strong></td>"
            f"<td style='padding:4px 10px 4px 0;color:#667085'>{esc(ship)}{esc(sold_out)}</td>"
            f"<td style='padding:4px 0'>{buy}</td></tr>"
        )
    rows = "".join(rows_list)
    deals_html = ""
    if deals:
        deals_html = "<p style='margin:18px 0 6px'><strong>Slickdeals matches</strong></p><ul style='padding-left:18px;margin:0'>" + "".join(
            f"<li style='margin:4px 0'><a href='{esc(d['url'])}'>{esc(d['title'])}</a></li>" for d in deals
        ) + "</ul>"
    html_body = f"""<!doctype html><html><body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#1f2328;line-height:1.45;max-width:640px">
<h2 style="font-size:18px;margin:0 0 8px">{esc(title)}</h2>
<p style="margin:0 0 12px">{esc(intro)}</p>
<p style="margin:0 0 12px"><strong>Current lowest:</strong> {esc(money(current, watch.get('currency') or 'USD'))}
{f' <a href="{esc(buy_url)}">Buy now</a>' if current is not None else ''}
{local_html}
{f"""<br><strong>Target price:</strong> {esc(money(watch['target_price'], watch.get('currency') or 'USD'))}""" if watch.get('target_price') is not None else ''}</p>
<table style="border-collapse:collapse;font-size:14px">{rows}</table>
{deals_html}
<p style="margin:18px 0 0"><a href="{esc(link)}">View offers</a> &middot; <a href="{esc(BASE_URL)}/">Manage watchlist</a></p>
</body></html>"""
    return html_body, "\n".join(text_parts)


def send_initial_email(watch: dict, offers: list[dict], current: float | None, deals: list[dict]) -> None:
    title = f"Watching: {watch['title']}"
    intro = "Added to your watchlist. I will email you when the lowest price drops"
    if watch.get("target_price") is not None:
        intro += f" or hits your target of {money(watch['target_price'], watch.get('currency') or 'USD')}."
    else:
        intro += "."
    source_name = "Board Game Oracle (Amazon + board game shops)" if watch["source"] == "boardgameoracle" else "direct store page"
    html_body, text_body = wrap_email(title, intro, watch, offers, current, deals, extra_lines=[f"Source: {source_name}"])
    send_email(f"Watching: {watch['title']} ({money(current, watch.get('currency') or 'USD')})", html_body, text_body)


def send_update_email(watch: dict, event: dict | None, deals: list[dict]) -> None:
    currency = watch.get("currency") or "USD"
    if event:
        reason = event["reason"]
        new_price = event.get("new_price")
        old_price = event.get("old_price")
        if reason == "drop":
            title = f"Price drop: {watch['title']} is {money(new_price, currency)}"
            intro = f"The lowest price dropped from {money(old_price, currency)} to {money(new_price, currency)}."
        elif reason == "target":
            title = f"Target hit: {watch['title']} is {money(new_price, currency)}"
            intro = f"The price hit your target of {money(watch.get('target_price'), currency)}."
        elif reason == "local_match":
            local = event.get("local_offer") or {}
            local_price = local.get("price")
            best_other = event.get("best_other_price")
            title = f"Local store match: {watch['title']} is {money(local_price, currency)} at {LOCAL_STORE_NAME}"
            intro = f"{LOCAL_STORE_NAME} has it in stock for {money(local_price, currency)}"
            if best_other is not None:
                intro += f", close to the best price elsewhere of {money(best_other, currency)}"
            intro += "."
        else:
            title = f"Back in stock: {watch['title']} at {money(new_price, currency)}"
            intro = "A tracked offer is available again."
        offers = event.get("offers") or []
        current = new_price
    else:
        title = f"Slickdeals: {watch['title']}"
        intro = "New Slickdeals posts match this watchlist item."
        offers = json.loads(watch.get("last_offers") or "[]")
        current = watch.get("last_price")
    html_body, text_body = wrap_email(title, intro, watch, offers, current, deals)
    send_email(title, html_body, text_body)


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------

def worker_tick() -> None:
    now = utcnow()
    for watch in list_watches():
        price_due = True
        last_checked = parse_iso(watch.get("last_checked_at"))
        if last_checked and now - last_checked < timedelta(minutes=PRICE_CHECK_MINUTES):
            price_due = False
        slick_due = True
        last_slick = parse_iso(watch.get("last_slick_checked_at"))
        if last_slick and now - last_slick < timedelta(minutes=SLICK_CHECK_MINUTES):
            slick_due = False
        if not price_due and not slick_due:
            continue
        event = None
        deals = []
        if price_due:
            event = refresh_price(watch["id"])
        if slick_due:
            deals = refresh_slick(watch["id"])
        if event or deals:
            fresh = get_watch(watch["id"])
            if fresh:
                try:
                    send_update_email(fresh, event, deals)
                except Exception as exc:
                    log.error("Failed sending update email for %s: %s", watch["id"], exc)


def worker_loop() -> None:
    time.sleep(5)
    while True:
        try:
            worker_tick()
        except Exception as exc:
            log.error("Worker tick failed: %s", exc)
        time.sleep(60)


# ---------------------------------------------------------------------------
# Web UI
# ---------------------------------------------------------------------------

CSS = """
:root{color-scheme:light dark;--bg:#f7f7f5;--surface:#ffffff;--text:#1f2328;--muted:#667085;--border:#e4e4e7;--accent:#0f766e;--accent-text:#ffffff;--danger:#b42318;--warn-bg:#fff7e6;--warn-border:#f2c94c;--badge:#f0fdfa;--badge-text:#0f766e}
@media (prefers-color-scheme:dark){:root{--bg:#141518;--surface:#1c1e22;--text:#f0f0f2;--muted:#9aa0a6;--border:#2e3238;--accent:#2dd4bf;--accent-text:#0b1412;--danger:#f97066;--warn-bg:#2b2414;--warn-border:#8a6a1f;--badge:#123b37;--badge-text:#99f6e4}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.45}
main{max-width:860px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:22px;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--muted);margin:0 0 22px;font-size:14px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px}
.form-row{display:grid;grid-template-columns:1fr 160px;gap:12px;align-items:end}
@media (max-width:640px){.form-row{grid-template-columns:1fr}}
label{display:block;font-size:13px;font-weight:600;margin:0 0 6px}
input[type=url],input[type=number]{width:100%;padding:10px 11px;border:1px solid var(--border);border-radius:7px;background:var(--bg);color:var(--text);font:inherit}
input:focus{outline:2px solid var(--accent);outline-offset:1px;border-color:transparent}
button{font:inherit;font-weight:600;border-radius:7px;border:1px solid transparent;padding:9px 14px;cursor:pointer}
.primary{background:var(--accent);color:var(--accent-text)}
.buy{display:inline-block;background:var(--accent);color:var(--accent-text);text-decoration:none;font-weight:600;padding:5px 12px;border-radius:7px;font-size:13px}
.ghost{background:transparent;color:var(--text);border-color:var(--border);padding:6px 10px;font-size:13px}
.danger{background:transparent;color:var(--danger);border-color:var(--border);padding:6px 10px;font-size:13px}
.msg{padding:10px 12px;border-radius:8px;margin:0 0 16px;border:1px solid var(--border);background:var(--surface)}
.msg.error{border-color:var(--danger);color:var(--danger)}
.msg.ok{border-color:var(--accent)}
.list{display:flex;flex-direction:column;gap:12px;margin-top:22px}
.item{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px}
.item-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
.item h2{font-size:16px;margin:0 0 4px}
.meta{color:var(--muted);font-size:13px}
.badge{display:inline-block;font-size:11px;font-weight:600;padding:2px 7px;border-radius:4px;background:var(--badge);color:var(--badge-text);vertical-align:1px;margin-left:6px}
.price-line{display:flex;flex-wrap:wrap;gap:6px 18px;margin:10px 0 8px;font-size:14px}
.price-line strong{font-size:17px}
.actions{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}
.offers{margin:8px 0 0;font-size:13px;color:var(--muted)}
.offers summary{cursor:pointer;color:var(--text);font-weight:600;font-size:13px}
.offers ul{margin:8px 0 0;padding-left:18px}
.offers li{margin:3px 0}
a{color:var(--accent)}
.err{color:var(--danger);font-size:13px;margin-top:8px}
.empty{color:var(--muted);text-align:center;padding:28px 0}
footer{color:var(--muted);font-size:12px;margin-top:24px}
"""


def csrf_token(handler: BaseHTTPRequestHandler) -> str:
    cookie = handler.headers.get("Cookie", "")
    m = re.search(r"(?:^|;\s*)wl_csrf=([A-Za-z0-9_-]+)", cookie)
    if m:
        return m.group(1)
    return secrets.token_urlsafe(24)


def fmt_time(value: str | None) -> str:
    if not value:
        return "never"
    return value.replace("T", " ").replace("Z", " UTC")


def page_html(message: str | None = None, error: str | None = None, csrf: str = "") -> str:
    esc = html_lib.escape
    watches = list_watches()
    msg_html = ""
    if error:
        msg_html = f'<div class="msg error" role="alert">{esc(error)}</div>'
    elif message:
        msg_html = f'<div class="msg ok" role="status">{esc(message)}</div>'
    items_html = []
    for w in watches:
        offers = json.loads(w.get("last_offers") or "[]")
        current = w.get("last_price")
        lowest = w.get("lowest_price")
        target = w.get("target_price")
        cur_text = money(current, w.get("currency") or "USD") if current is not None else "Out of stock"
        source_badge = "Board Game Oracle" if w["source"] == "boardgameoracle" else "Direct"
        source_link = w.get("source_url") or w.get("input_url")
        best_store = ""
        best_url = source_link
        if current is not None:
            for o in offers:
                if availability_ok(o.get("availability", "in_stock")) and abs(float(o.get("price") or 0) - float(current)) < 0.005:
                    best_store = str(o.get("store") or "")
                    best_url = o.get("url") or source_link
                    break
        price_bits = [f'<strong>{esc(cur_text)}</strong>']
        if best_store:
            price_bits.append(f'<span>at {esc(best_store)}</span>')
        if current is not None:
            price_bits.append(f'<a class="buy" href="{esc(best_url)}" target="_blank" rel="noopener noreferrer">Buy now</a>')
        if lowest is not None and current is not None and lowest < current - 0.005:
            price_bits.append(f'<span>all-time low {esc(money(lowest, w.get("currency") or "USD"))}</span>')
        if target is not None:
            hit = bool(w.get("target_hit"))
            price_bits.append(f'<span>target {esc(money(target, w.get("currency") or "USD"))}{" (hit)" if hit else ""}</span>')
        local_offer, local_close, _local_best_other = local_match_state(offers)
        if local_offer:
            if availability_ok(local_offer.get("availability", "in_stock")) and parse_price(local_offer.get("price")):
                local_label = f'<a href="{esc(str(local_offer.get("url") or "#"))}" target="_blank" rel="noopener noreferrer">{esc(LOCAL_STORE_NAME)}</a>: {esc(money(local_offer.get("price"), local_offer.get("currency") or "USD"))}'
                if local_close:
                    local_label += " (close to best)"
            else:
                local_label = f"{esc(LOCAL_STORE_NAME)}: out of stock"
            price_bits.append(f'<span>local {local_label}</span>')
        offer_html = ""
        if offers:
            offer_lis = []
            for o in sort_offers(offers)[:25]:
                store_name = str(o.get('store') or 'Store') + (" (local)" if o.get("local") else "")
                if o.get('url'):
                    store_html = f'<a href="{esc(str(o["url"]))}" target="_blank" rel="noopener noreferrer">{esc(store_name)}</a>'
                else:
                    store_html = esc(store_name)
                ship = f" ({esc(str(o.get('shipping')))})" if o.get('shipping') else ""
                sold = '' if availability_ok(o.get('availability', 'in_stock')) else ' (out of stock)'
                offer_lis.append(f"<li>{store_html}: {esc(money(o.get('price'), o.get('currency') or 'USD'))}{ship}{sold}</li>")
            lis = "".join(offer_lis)
            offer_html = f'<details class="offers"><summary>{len(offers)} offer{"s" if len(offers) != 1 else ""}</summary><ul>{lis}</ul></details>'
        err_html = f'<div class="err">Last error: {esc(w.get("last_error") or "")}</div>' if w.get("last_error") else ""
        items_html.append(f"""<article class="item">
  <div class="item-head">
    <div>
      <h2>{esc(w['title'])} <span class="badge">{esc(source_badge)}</span></h2>
      <div class="meta"><a href="{esc(source_link)}" target="_blank" rel="noopener noreferrer">Product page</a> &middot; checked {esc(fmt_time(w.get('last_checked_at')))}</div>
    </div>
  </div>
  <div class="price-line">{''.join(price_bits)}</div>
  {offer_html}
  {err_html}
  <div class="actions">
    <form method="post" action="/check/{w['id']}"><input type="hidden" name="csrf" value="{esc(csrf)}"><button class="ghost" type="submit">Check now</button></form>
    <form method="post" action="/delete/{w['id']}"><input type="hidden" name="csrf" value="{esc(csrf)}"><button class="danger" type="submit">Remove</button></form>
  </div>
</article>""")
    if not items_html:
        items_html.append('<div class="empty">Nothing watched yet. Paste a product URL above.</div>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Watchlist</title><style>{CSS}</style></head>
<body><main>
<h1>Watchlist</h1>
<p class="sub">Paste one product URL. Amazon and board game shops route through Board Game Oracle; other stores are read directly. Slickdeals posts for each item are matched automatically.</p>
{msg_html}
<section class="card">
<form method="post" action="/add">
<input type="hidden" name="csrf" value="{esc(csrf)}">
<div class="form-row">
<div><label for="url">Product URL</label><input id="url" name="url" type="url" required placeholder="https://www.amazon.com/dp/... or board game shop URL" autofocus></div>
<div><label for="target_price">Target price (optional)</label><input id="target_price" name="target_price" type="number" min="0.01" step="0.01" placeholder="USD"></div>
</div>
<div style="margin-top:12px"><button class="primary" type="submit">Add watch</button></div>
</form>
</section>
<section class="list">{''.join(items_html)}</section>
<footer>Alerts by email. Price checks every {PRICE_CHECK_MINUTES} min, Slickdeals every {SLICK_CHECK_MINUTES} min.</footer>
</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "Watchlist/1.0"

    def log_message(self, fmt, *args):
        log.info("%s %s", self.address_string(), fmt % args)

    def _send(self, code: int, body: str | bytes, content_type: str = "text/html; charset=utf-8", extra_headers: dict | None = None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location: str):
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.end_headers()

    def _cookie_header(self, csrf: str) -> dict:
        secure = "; Secure" if BASE_URL.startswith("https://") else ""
        return {"Set-Cookie": f"wl_csrf={csrf}; Path=/; HttpOnly; SameSite=Lax{secure}"}

    def _render(self, code: int = 200, message: str | None = None, error: str | None = None, csrf: str | None = None):
        token = csrf or csrf_token(self)
        body = page_html(message=message, error=error, csrf=token)
        self._send(code, body, extra_headers=self._cookie_header(token))

    def _request_host(self) -> str:
        return self.headers.get("Host", "").split(":")[0].strip().lower()

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        if self._request_host() == MCP_PUBLIC_HOST and parsed.path not in ("/mcp", "/healthz"):
            self._send(404, "Not found\n", "text/plain; charset=utf-8")
            return
        if parsed.path == "/healthz":
            self._send(200, "ok\n", "text/plain; charset=utf-8")
            return
        if parsed.path == "/mcp":
            self._send(405, "Use POST for the MCP endpoint\n", "text/plain; charset=utf-8", extra_headers={"Allow": "POST"})
            return
        if parsed.path == "/":
            qs = urllib.parse.parse_qs(parsed.query)
            self._render(message=(qs.get("msg") or [None])[0], error=(qs.get("error") or [None])[0])
            return
        self._send(404, "Not found\n", "text/plain; charset=utf-8")

    def _mcp_auth_ok(self) -> bool:
        if not MCP_TOKEN:
            return True
        supplied = self.headers.get("Authorization", "")
        if supplied.lower().startswith("bearer "):
            supplied = supplied[7:].strip()
        else:
            supplied = self.headers.get("X-MCP-Token", "").strip()
        return bool(supplied) and hmac.compare_digest(supplied, MCP_TOKEN)

    def _handle_mcp(self, raw: str):
        if not self._mcp_auth_ok():
            body = {"jsonrpc": "2.0", "id": None, "error": {"code": -32001, "message": "Unauthorized"}}
            self._send(401, json.dumps(body), "application/json")
            return
        try:
            message = json.loads(raw) if raw.strip() else None
        except json.JSONDecodeError:
            body = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            self._send(400, json.dumps(body), "application/json")
            return
        response = mcp_dispatch(message)
        if response is None:
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._send(200, json.dumps(response, ensure_ascii=False), "application/json")

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        if self._request_host() == MCP_PUBLIC_HOST and parsed.path != "/mcp":
            self._send(404, "Not found\n", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length") or "0")
        if length > 65536:
            self._send(413, "Payload too large\n", "text/plain; charset=utf-8")
            return
        raw = self.rfile.read(length).decode("utf-8", "replace")
        if parsed.path == "/mcp":
            self._handle_mcp(raw)
            return
        form = urllib.parse.parse_qs(raw)
        cookie = self.headers.get("Cookie", "")
        m = re.search(r"(?:^|;\s*)wl_csrf=([A-Za-z0-9_-]+)", cookie)
        supplied = (form.get("csrf") or [""])[0]
        if not m or not supplied or not hmac.compare_digest(m.group(1), supplied):
            self._render(403, error="Form expired. Reload and try again.")
            return
        try:
            if parsed.path == "/add":
                url = (form.get("url") or [""])[0]
                raw_target = (form.get("target_price") or [""])[0].strip()
                target = None
                if raw_target:
                    try:
                        target = float(raw_target)
                    except ValueError as exc:
                        raise ValueError("Target price must be a number") from exc
                    if target <= 0 or target > 1_000_000:
                        raise ValueError("Target price must be a positive number")
                watch = add_watch(url, target)
                q = urllib.parse.urlencode({"msg": f"Watching {watch['title']}"})
                self._redirect("/?" + q)
                return
            if parsed.path.startswith("/delete/") or parsed.path.startswith("/check/"):
                try:
                    watch_id = int(parsed.path.rsplit("/", 1)[1])
                except ValueError:
                    raise ValueError("Invalid watch id")
                watch = get_watch(watch_id)
                if not watch:
                    raise ValueError("Watch not found")
                if parsed.path.startswith("/delete/"):
                    delete_watch(watch_id)
                    self._redirect("/?" + urllib.parse.urlencode({"msg": "Removed watch"}))
                    return
                fresh, _event, _deals = check_watch_now(watch_id)
                price = fresh.get("last_price")
                msg = f"Checked {fresh['title']}: lowest {money(price, fresh.get('currency') or 'USD')}" if price is not None else f"Checked {fresh['title']}: out of stock"
                self._redirect("/?" + urllib.parse.urlencode({"msg": msg}))
                return
            self._render(404, error="Not found")
        except Exception as exc:
            log.warning("POST %s failed: %s", parsed.path, exc)
            self._render(400, error=str(exc))


def main() -> None:
    init_db()
    threading.Thread(target=worker_loop, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    log.info("Watchlist listening on :%s, base=%s", PORT, BASE_URL)
    server.serve_forever()


if __name__ == "__main__":
    main()
