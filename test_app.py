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


if __name__ == "__main__":
    unittest.main()
