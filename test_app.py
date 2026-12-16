import json
import unittest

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


if __name__ == "__main__":
    unittest.main()
