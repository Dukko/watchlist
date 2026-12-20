import http.client
import json
import os
import tempfile
import threading
import unittest
import urllib.parse
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from unittest import mock

import app


class ParsingTests(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(
            app.clean_title("Amazon.com: Sky Team | Work Together to Land the Plane | Toys & Games"),
            "Sky Team",
        )
        self.assertEqual(app.clean_title("SONOFF Zigbee/Thread USB Dongle | Dongle Plus MG24"), "SONOFF Zigbee/Thread USB Dongle")

    def test_normalize_url_drops_tracking(self):
        url = "https://www.amazon.com/dp/B07B7TTRDF?tag=thewire06-20&th=1"
        self.assertEqual(app.normalize_url(url), "https://www.amazon.com/dp/B07B7TTRDF")

    def test_slickdeals_match(self):
        self.assertTrue(app.slick_title_matches("Jaipur Board Game (New Edition) $12.50", ["jaipur"]))
        self.assertTrue(app.slick_title_matches("Sky Team Board Game $29.99", ["sky", "team"]))
        self.assertFalse(app.slick_title_matches("Unrelated TV deal", ["sky", "team"]))
        self.assertTrue(app.slick_title_matches("SONOFF Zigbee USB Dongle $28.70", ["sonoff", "zigbee", "thread", "usb"]))

    def test_jsonld_offer_extraction(self):
        html = '''<html><head><title>Widget</title>
        <script type="application/ld+json">''' + json.dumps({
            "@context": "https://schema.org",
            "@type": "Product",
            "name": "Widget",
            "offers": {"@type": "Offer", "price": "19.99", "priceCurrency": "USD", "availability": "https://schema.org/InStock"},
        }) + '''</script></head><body></body></html>'''
        meta = app.extract_metadata(html, "https://shop.example/widget")
        self.assertEqual(meta["title"], "Widget")
        self.assertEqual(len(meta["offers"]), 1)
        self.assertEqual(meta["offers"][0]["price"], 19.99)
        self.assertEqual(meta["offers"][0]["availability"], "in_stock")

    def test_local_store_match_threshold(self):
        self.assertTrue(app.local_is_close(29.99, 29.99))
        self.assertTrue(app.local_is_close(31.99, 29.99))
        self.assertFalse(app.local_is_close(32.99, 29.99))
        local_offer = {"local": True, "price": 31.99, "availability": "in_stock", "store": app.LOCAL_STORE_NAME}
        other = {"price": 29.99, "availability": "in_stock", "store": "Other"}
        _, close, best = app.local_match_state([local_offer, other])
        self.assertTrue(close)
        self.assertEqual(best, 29.99)
        local_offer["availability"] = "out_of_stock"
        _, close, _ = app.local_match_state([local_offer, other])
        self.assertFalse(close)

    def test_mcp_initialize_and_tools(self):
        res = app.mcp_dispatch({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        self.assertEqual(res["result"]["serverInfo"]["name"], "watchlist")
        tools = app.mcp_dispatch({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertEqual(names, {"watchlist_add", "watchlist_list", "watchlist_check", "watchlist_remove"})

    def test_amazon_book_dom_fallback(self):
        html = '''<html><head><title>Book: Author: 9781534312012: Amazon.com: Books</title></head>
        <body><span id="productTitle"> Kill 6 Billion Demons Book 3 </span>
        <div id="availability"><span>In Stock</span></div>
        <div id="corePrice_feature_div"><span class="a-price"><span class="a-offscreen">$15.83</span></span></div>
        </body></html>'''
        meta = app.extract_metadata(html, "https://www.amazon.com/dp/1534312013/")
        self.assertEqual(meta["title"], "Kill 6 Billion Demons Book 3")
        self.assertEqual(len(meta["offers"]), 1)
        self.assertEqual(meta["offers"][0]["price"], 15.83)
        self.assertEqual(meta["offers"][0]["currency"], "USD")
        self.assertEqual(meta["offers"][0]["store"], "Amazon")

    def test_total_price_includes_shipping(self):
        offer = {"price": 9.19, "shipping_cost": 4.99}
        self.assertAlmostEqual(app.offer_total(offer), 14.18)
        rows = app.sort_offers([
            {"store": "Abe", "price": 9.19, "shipping_cost": 4.99, "availability": "in_stock"},
            {"store": "Other", "price": 12.50, "availability": "in_stock"},
        ])
        self.assertEqual(rows[0]["store"], "Other")
        self.assertEqual([x["store"] for x in app.sort_offers(rows)], ["Other", "Abe"])
        abe_fragment = '<a data-csa-c-cost="9.19" data-csa-c-shipping-cost="4.99">x</a>'
        offers = app.enrich_shipping_from_html(abe_fragment, [{"store": "abebooks", "price": 9.19}], "https://www.abebooks.com/x")
        self.assertEqual(offers[0]["shipping_cost"], 4.99)

    def test_slickdeals_only_last_7_days(self):
        rss = """<rss><channel>
        <item><title>Jaipur old deal</title><link>https://slickdeals.net/f/1</link><pubDate>Wed, 01 Jan 2020 10:00:00 +0000</pubDate></item>
        <item><title>Jaipur recent deal</title><link>https://slickdeals.net/f/2</link><pubDate>Tue, 15 Dec 2026 10:00:00 +0000</pubDate></item>
        </channel></rss>"""
        now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
        items = app.slick_parse_rss(rss, ["jaipur"], now=now)
        self.assertEqual([i["url"] for i in items], ["https://slickdeals.net/f/2"])

    def test_multi_store_title_and_currency_filter(self):
        self.assertTrue(app.titles_look_same("Kill 6 Billion Demons Book 3", "Kill 6 Billion Demons Book 3: Seeker of Thrones"))
        self.assertFalse(app.titles_look_same("Kill 6 Billion Demons Book 3", "Kill 6 Billion Demons Book 5"))
        html = '''<html><head><script type="application/ld+json">{"@type":"Product","name":"Kill 6 Billion Demons Book 3","offers":{"@type":"Offer","price":"16.99","priceCurrency":"EUR","availability":"https://schema.org/InStock"}}</script></head></html>'''
        self.assertIsNone(app._offer_from_search_html(html, "https://example.com/p", "Kill 6 Billion Demons Book 3", "USD"))
        self.assertIsNotNone(app._offer_from_search_html(html, "https://example.com/p", "Kill 6 Billion Demons Book 3", "EUR"))


def _jsonld_page(price: float, title: str = "Sample Widget") -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": title,
        "offers": {
            "@type": "Offer",
            "price": f"{price:.2f}",
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock",
        },
    }
    return '<html><head><script type="application/ld+json">' + json.dumps(data) + "</script></head></html>"


def insert_watch(
    *,
    title="Sky Team",
    source="boardgameoracle",
    ref="sky-team",
    price=18.99,
    lowest=18.99,
    target=20.00,
    offers=None,
    notes="",
    history=None,
):
    now = app.iso_now()
    offers = offers if offers is not None else [
        {"store": "Other Shop", "price": 18.99, "currency": "USD", "availability": "in_stock", "url": "https://shop.example/p"},
        {"store": app.LOCAL_STORE_NAME, "price": 20.99, "currency": "USD", "availability": "in_stock", "url": "https://allsystemsgo.games/products/x", "local": True},
        {"store": "Sold Out Shop", "price": 17.00, "currency": "USD", "availability": "out_of_stock", "url": "https://sold.example/p"},
    ]
    hit = 1 if (target is not None and price is not None and price <= target + 1e-9) else 0
    with app.db() as conn:
        cur = conn.execute(
            """INSERT INTO watches
               (input_url, source, source_ref, source_url, title, currency, target_price,
                lowest_price, last_price, last_offers, target_hit, last_checked_at,
                slick_query, slick_terms, last_slick_checked_at, created_at, local_handle, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                "https://shop.example/input", source, ref, f"https://shop.example/{ref}",
                title, "USD", target, lowest, price, json.dumps(offers), hit, now,
                "sky team", '["sky","team"]', now, now, None, notes,
            ),
        )
        watch_id = int(cur.lastrowid)
        points = history if history is not None else ([{"price": price, "checked_at": now}] if price is not None else [])
        for point in points:
            conn.execute(
                "INSERT INTO price_history(watch_id, price, checked_at) VALUES (?,?,?)",
                (watch_id, point["price"], point["checked_at"]),
            )
        conn.execute(
            "INSERT INTO slick_seen(watch_id, item_key, title, url, found_at) VALUES (?,?,?,?,?)",
            (watch_id, "deal-1", "Sky Team deal $19.99", "https://slickdeals.example/sky-team", now),
        )
    return watch_id



class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB_PATH
        app.DB_PATH = os.path.join(self.tmp.name, "watchlist.db")
        app.init_db()
        with app._refresh_lock:
            app._refresh_state.update(
                {"running": False, "done": 0, "total": 0, "errors": 0, "current": "", "started_at": None, "finished_at": None}
            )

    def tearDown(self):
        with app._refresh_lock:
            app._refresh_state.update(
                {"running": False, "done": 0, "total": 0, "errors": 0, "current": "", "started_at": None, "finished_at": None}
            )
        app.DB_PATH = self.old_db
        self.tmp.cleanup()

    def _insert_watch(self, **kwargs):
        return insert_watch(**kwargs)

    def test_target_note_history_and_undo(self):
        wid = self._insert_watch(
            history=[
                {"price": 22.99, "checked_at": "2026-12-01T10:00:00Z"},
                {"price": 18.99, "checked_at": "2026-12-16T10:00:00Z"},
            ],
            notes="",
        )
        self.assertFalse(app.update_target(wid, 15.0)["target_hit"])
        self.assertTrue(app.update_target(wid, 19.0)["target_hit"])
        self.assertFalse(app.update_target(wid, None)["target_hit"])
        self.assertIsNone(app.get_watch(wid)["target_price"])
        with self.assertRaises(ValueError):
            app.update_target(wid, -5)

        self.assertEqual(app.update_note(wid, "  Gift for Sam  ")["notes"], "Gift for Sam")
        with self.assertRaises(ValueError):
            app.update_note(wid, "x" * 1001)

        token = app.delete_watch(wid)
        self.assertIsNotNone(token)
        self.assertIsNone(app.get_watch(wid))
        self.assertEqual(len(app.list_watches()), 0)
        new_id, title = app.restore_watch(token)
        restored = app.get_watch(new_id)
        self.assertEqual(title, "Sky Team")
        self.assertEqual(restored["title"], "Sky Team")
        self.assertEqual(restored["notes"], "Gift for Sam")
        self.assertIsNone(restored["target_price"])
        history = app.price_history(new_id)
        self.assertEqual([p["price"] for p in history], [22.99, 18.99])
        self.assertEqual(len(app.recent_deals(new_id)), 1)
        with self.assertRaises(ValueError):
            app.restore_watch(token)

    def test_purchase_state_roundtrip_and_page(self):
        wid = self._insert_watch(notes="Gift for Sam")
        updated = app.update_purchased(wid, True)
        self.assertTrue(updated["purchased_at"])
        self.assertTrue(app.watch_summary(updated)["purchased"])
        html = app.page_html(csrf="tok")
        for needle in ('data-tab="purchased"', 'data-purchased="1"', "tag-purchased", "Mark not purchased"):
            self.assertIn(needle, html, needle)
        self.assertNotIn("tag-hit", html)
        token = app.delete_watch(wid)
        new_id, _title = app.restore_watch(token)
        self.assertTrue(app.get_watch(new_id)["purchased_at"])
        cleared = app.update_purchased(new_id, False)
        self.assertIsNone(cleared["purchased_at"])
        self.assertIn("Mark purchased", app.page_html(csrf="tok"))
        with self.assertRaises(ValueError):
            app.update_purchased(99999, True)

    def test_purchased_watch_skips_update_email(self):
        wid = self._insert_watch()
        app.update_purchased(wid, True)
        event = {"reason": "target", "new_price": 18.99, "old_price": 20.0}
        with (
            mock.patch.object(app, "refresh_price", return_value=event),
            mock.patch.object(app, "refresh_slick", return_value=[]),
            mock.patch.object(app, "send_update_email") as send,
        ):
            app.check_watch_now(wid)
            send.assert_not_called()
            app.update_purchased(wid, False)
            app.check_watch_now(wid)
            send.assert_called_once()

    def test_refresh_records_history_only_when_price_changes(self):
        wid = self._insert_watch(
            title="Sample Widget",
            source="direct",
            ref="https://shop.example/p",
            price=20.00,
            lowest=20.00,
            target=15.00,
            offers=[{"store": "shop.example", "price": 20.00, "currency": "USD", "availability": "in_stock", "url": "https://shop.example/p"}],
            history=[{"price": 20.00, "checked_at": "2026-01-01T00:00:00Z"}],
        )
        with mock.patch.object(app, "MIN_DROP_PERCENT", 0), mock.patch.object(app, "fetch_page_html", return_value=_jsonld_page(18.00)):
            event = app.refresh_price(wid, raise_errors=True)
            self.assertEqual(event["reason"], "drop")
            self.assertEqual(app.get_watch(wid)["last_price"], 18.00)
            app.refresh_price(wid, raise_errors=True)
            self.assertEqual([p["price"] for p in app.price_history(wid)], [20.00, 18.00])
        with mock.patch.object(app, "MIN_DROP_PERCENT", 0), mock.patch.object(app, "fetch_page_html", return_value=_jsonld_page(21.00)):
            app.refresh_price(wid, raise_errors=True)
        self.assertEqual([p["price"] for p in app.price_history(wid)], [20.00, 18.00, 21.00])
        self.assertEqual(app.get_watch(wid)["lowest_price"], 18.00)

    def test_refresh_all_reports_progress_and_errors(self):
        first = self._insert_watch(title="First", ref="first")
        second = self._insert_watch(title="Second", ref="second")
        calls = []

        def fake_check(watch_id):
            calls.append(watch_id)
            if watch_id == second:
                raise RuntimeError("upstream timed out")
            return app.get_watch(watch_id), None, []

        with mock.patch.object(app, "check_watch_now", side_effect=fake_check):
            state = app.start_refresh_all()
            self.assertTrue(state["running"])
            self.assertEqual(state["total"], 2)
            for thread in list(threading.enumerate()):
                if thread.name == "refresh-all":
                    thread.join(2)
            final = app.refresh_all_status()
        self.assertFalse(final["running"])
        self.assertEqual(final["done"], 2)
        self.assertEqual(final["errors"], 1)
        self.assertEqual(set(calls), {first, second})

    def test_page_renders_redesign_controls(self):
        wid = self._insert_watch(
            history=[
                {"price": 22.99, "checked_at": "2026-12-01T10:00:00Z"},
                {"price": 18.99, "checked_at": "2026-12-16T10:00:00Z"},
            ],
            notes="Gift for Sam",
        )
        html = app.page_html(message="Saved", undo="undo-token", csrf="tok", next_path="/?tab=hit&sort=gap&msg=old")
        for needle in (
            'id="search"', 'data-tab="hit"', 'id="sort"', "Edit target", "Store offers",
            "Price trail", "Save note", "Target hit", "Local match", "Slickdeals matches",
            'class="trail-chart"', 'action="/restore/undo-token"', 'data-localmatch="1"',
            'data-price="18.99"', 'data-gap="1.01"', "Gift for Sam",
            'href="/app.css"', 'src="/app.js"', 'href="/favicon.svg?v=2"',
            'href="/favicon-32.png?v=2"', 'href="/favicon.ico?v=2"',
            'href="/apple-touch-icon.png?v=2"',
            'data-tab="purchased"', "Mark purchased", 'data-purchased="0"',
            'id="product-results"', "Product name or URL", "Type a product name",
        ):
            self.assertIn(needle, html, needle)
        self.assertIn(f'id="watch-{wid}"', html)
        self.assertNotIn("msg=old", html)
        self.assertIn("value=\"/?tab=hit&amp;sort=gap\"", html)

    def test_product_match_heuristics(self):
        self.assertEqual(app.title_match_score("wingspan", "Wingspan"), 1.0)
        self.assertGreater(
            app.title_match_score("wingspan", "Wingspan"),
            app.title_match_score("wingspan", "Wingspan Asia"),
        )
        self.assertGreater(
            app.title_match_score("wingspan", "Wingspan Asia"),
            app.title_match_score("wingspan", "Wyrmspan"),
        )
        self.assertGreater(app.title_match_score("wingpsan", "Wingspan"), 0.2)
        self.assertTrue(app._web_result_is_product("https://www.amazon.com/dp/B07YQ641NQ"))
        self.assertFalse(app._web_result_is_product("https://en.wikipedia.org/wiki/Wingspan"))

    def test_product_search_ranks_dedupes_and_marks_watched(self):
        app._PRODUCT_SEARCH_CACHE.clear()
        self._insert_watch(title="Wingspan", ref="bgo-wing")
        bgo = [
            {"key": "bgo-wing", "title": "Wingspan", "slug": "wingspan",
             "lowest_price": {"price": 55, "currency": "USD", "merchantShortName": "Amazon"}},
            {"key": "bgo-asia", "title": "Wingspan Asia", "slug": "wingspan-asia",
             "lowest_price": {"price": 36, "merchantShortName": "Game Nerdz"}},
            {"key": "bgo-pocket", "title": "Wingspan Pocket", "slug": "wingspan-pocket", "lowest_price": {}},
        ]
        local = [
            {"title": "Wingspan", "handle": "wingspan", "price": "39.99", "available": True},
            {"title": "Wingspan: Oceania Expansion", "handle": "wingspan-oceania", "price": "29.99", "available": True},
        ]
        web = [
            {"title": "Wingspan – Stonemaier Games", "url": "https://stonemaiergames.com/games/wingspan"},
            {"title": "Wingspan | BoardGameGeek", "url": "https://boardgamegeek.com/boardgame/266192/wingspan"},
            {"title": "Unrelated product", "url": "https://example.com/products/unrelated"},
        ]
        with (
            mock.patch.object(app, "bgo_search_candidates", return_value=bgo),
            mock.patch.object(app, "local_suggest_products", return_value=local),
            mock.patch.object(app, "degoog_search", return_value=web),
        ):
            results = app.product_search("wingspan")
        self.assertEqual([r["title"] for r in results], ["Wingspan", "Wingspan Asia", "Wingspan Pocket"])
        self.assertEqual(results[0]["source"], "boardgameoracle")
        self.assertTrue(results[0]["watched"])
        self.assertEqual(results[0]["price"], 55.0)
        self.assertFalse(results[1]["watched"])
        app._PRODUCT_SEARCH_CACHE.clear()

    def test_product_search_uses_local_and_web_fallbacks(self):
        app._PRODUCT_SEARCH_CACHE.clear()
        local = [{"title": "Wingspan", "handle": "wingspan", "price": "39.99", "available": True}]
        web = []
        with (
            mock.patch.object(app, "bgo_search_candidates", return_value=[]),
            mock.patch.object(app, "local_suggest_products", return_value=local),
            mock.patch.object(app, "degoog_search", return_value=web),
        ):
            results = app.product_search("wingspan")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source"], "local")
        self.assertEqual(results[0]["price"], 39.99)
        self.assertTrue(results[0]["url"].endswith("/products/wingspan"))
        web = [{"title": "SONOFF Zigbee 3.0 USB Dongle Plus | ZBDongle-E",
                "url": "https://sonoff.tech/en-us/products/sonoff-zigbee-3-0-usb-dongle-plus-zbdongle-e"}]
        with (
            mock.patch.object(app, "bgo_search_candidates", return_value=[]),
            mock.patch.object(app, "local_suggest_products", return_value=[]),
            mock.patch.object(app, "degoog_search", return_value=web),
        ):
            results = app.product_search("sonoff zigbee dongle")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["source"], "web")
        self.assertIsNone(results[0]["price"])
        app._PRODUCT_SEARCH_CACHE.clear()

    def test_clean_paths_and_flash_urls(self):
        self.assertEqual(app.clean_view_path("//evil.example/x"), "/")
        self.assertEqual(app.clean_view_path("/?q=sky&tab=hit&msg=x&undo=t&add=1"), "/?q=sky&tab=hit")
        url = app.with_flash("/?q=sky&bad=1", msg="Saved", extra={"undo": "tok"}, anchor="watch-3")
        parsed = urllib.parse.urlsplit(url)
        self.assertEqual(parsed.path, "/")
        self.assertEqual(parsed.fragment, "watch-3")
        query = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(query["q"], ["sky"])
        self.assertEqual(query["msg"], ["Saved"])
        self.assertEqual(query["undo"], ["tok"])
        self.assertNotIn("bad", query)


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = app.DB_PATH
        app.DB_PATH = os.path.join(self.tmp.name, "watchlist.db")
        app.init_db()
        self.log_patch = mock.patch.object(app.Handler, "log_message", lambda *args, **kwargs: None)
        self.log_patch.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.wid = insert_watch(history=[{"price": 22.99, "checked_at": "2026-12-01T10:00:00Z"}, {"price": 18.99, "checked_at": "2026-12-16T10:00:00Z"}])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)
        self.log_patch.stop()
        app.DB_PATH = self.old_db
        self.tmp.cleanup()

    def _request(self, method, path, data=None, cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Cookie": cookie} if cookie else {}
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        headers_out = {k.lower(): v for k, v in response.getheaders()}
        conn.close()
        return response.status, headers_out, raw

    def test_product_search_endpoint_and_bgo_add(self):
        results = [{"title": "Wingspan", "bgo_key": "K1", "source": "boardgameoracle"}]
        with mock.patch.object(app, "product_search", return_value=results) as search:
            status, headers, body = self._request("GET", "/product-search?q=wingspan")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"query": "wingspan", "results": results})
        search.assert_called_once_with("wingspan")

        _, headers, _ = self._request("GET", "/")
        cookie = headers["set-cookie"].split(";", 1)[0]
        csrf = cookie.split("=", 1)[1]
        with mock.patch.object(app, "add_watch", return_value={"id": 9, "title": "Wingspan"}) as add:
            status, headers, _ = self._request(
                "POST", "/add",
                {"csrf": csrf, "url": "https://www.boardgameoracle.com/boardgame/price/K1/wingspan",
                 "bgo_key": "K1", "bgo_title": "Wingspan", "bgo_slug": "wingspan", "next": "/"},
                cookie,
            )
        self.assertEqual(status, 303)
        self.assertIn("Watching+Wingspan", headers["location"])
        add.assert_called_once_with(
            "https://www.boardgameoracle.com/boardgame/price/K1/wingspan",
            None,
            forced_bgo_item={"key": "K1", "title": "Wingspan", "slug": "wingspan"},
        )
        status, headers, _ = self._request(
            "POST", "/add",
            {"csrf": csrf, "url": "https://www.boardgameoracle.com/boardgame/price/K1/wingspan",
             "bgo_key": "../bad", "bgo_title": "Wingspan", "next": "/"},
            cookie,
        )
        self.assertEqual(status, 303)
        self.assertIn("error=", headers["location"])

    def test_static_assets_and_security_headers(self):
        status, headers, body = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("script-src 'self'", headers["content-security-policy"])
        self.assertIn("font-src 'self'", headers["content-security-policy"])
        cookie = headers["set-cookie"].split(";", 1)[0]
        self.assertTrue(cookie.startswith("wl_csrf="))
        status, headers, body = self._request("GET", "/app.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers["content-type"])
        self.assertIn(b"Barlow Semi Condensed", body)
        status, headers, body = self._request("GET", "/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["content-type"])
        status, headers, body = self._request("GET", "/fonts/barlow-400.woff2")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "font/woff2")
        status, headers, body = self._request("GET", "/favicon.svg")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "image/svg+xml")
        self.assertIn(b"<svg", body)
        status, headers, body = self._request("GET", "/refresh-status")
        self.assertEqual(status, 200)
        self.assertIn("running", json.loads(body))

    def test_csrf_and_target_note_delete_undo_roundtrip(self):
        _, headers, _ = self._request("GET", "/")
        cookie = headers["set-cookie"].split(";", 1)[0]
        csrf = cookie.split("=", 1)[1]

        status, _, body = self._request("POST", f"/target/{self.wid}", {"csrf": "wrong", "target_price": "12"}, cookie)
        self.assertEqual(status, 403)
        self.assertIn(b"Form expired", body)

        status, headers, _ = self._request(
            "POST", f"/target/{self.wid}",
            {"csrf": csrf, "target_price": "15.50", "next": "/?sort=gap&bad=1"}, cookie,
        )
        self.assertEqual(status, 303)
        location = headers["location"]
        self.assertTrue(location.startswith("/?sort=gap&msg="), location)
        self.assertTrue(location.endswith(f"#watch-{self.wid}"), location)
        self.assertNotIn("bad=1", location)
        self.assertEqual(app.get_watch(self.wid)["target_price"], 15.5)
        self.assertEqual(app.get_watch(self.wid)["target_hit"], 0)

        status, headers, _ = self._request(
            "POST", f"/note/{self.wid}",
            {"csrf": csrf, "note": "Pick up at the shop", "next": "/"}, cookie,
        )
        self.assertEqual(status, 303)
        self.assertIn("msg=Note+saved", headers["location"])
        self.assertEqual(app.get_watch(self.wid)["notes"], "Pick up at the shop")

        status, headers, _ = self._request(
            "POST", f"/purchased/{self.wid}",
            {"csrf": csrf, "purchased": "1", "next": "/?tab=purchased"}, cookie,
        )
        self.assertEqual(status, 303)
        self.assertIn("msg=Marked", headers["location"])
        self.assertIn("tab=purchased", headers["location"])
        self.assertIsNotNone(app.get_watch(self.wid)["purchased_at"])
        status, headers, _ = self._request(
            "POST", f"/purchased/{self.wid}",
            {"csrf": csrf, "purchased": "0", "next": "/"}, cookie,
        )
        self.assertEqual(status, 303)
        self.assertIsNone(app.get_watch(self.wid)["purchased_at"])

        status, headers, _ = self._request("POST", f"/delete/{self.wid}", {"csrf": csrf, "next": "/"}, cookie)
        self.assertEqual(status, 303)
        token = urllib.parse.parse_qs(urllib.parse.urlsplit(headers["location"]).query)["undo"][0]
        self.assertIsNone(app.get_watch(self.wid))
        status, headers, _ = self._request("POST", f"/restore/{token}", {"csrf": csrf, "next": "/"}, cookie)
        self.assertEqual(status, 303)
        self.assertIn("#watch-", headers["location"])
        self.assertEqual(len(app.list_watches()), 1)
        self.assertEqual(app.get_watch(app.list_watches()[0]["id"])["notes"], "Pick up at the shop")

        # A malformed action id redirects with an error instead of crashing.
        status, headers, _ = self._request("POST", "/delete/nope", {"csrf": csrf, "next": "/"}, cookie)
        self.assertEqual(status, 303)
        self.assertIn("error=", headers["location"])


if __name__ == "__main__":
    unittest.main()
