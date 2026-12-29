"""Batch import tests use only synthetic, temporary XML fixtures."""
import tempfile
import unittest
from pathlib import Path

from build_price_batch import build_batch
from test_import_price_feed import AS_OF, PRICE, PROMO

URL = "https://example.invalid/TEST"


class TestBatch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, kind, store, stamp, text):
        path = self.folder / f"{kind}Full0000000000001-001-{store}-{stamp}.xml"
        path.write_text(text.replace("<StoreId>001", f"<StoreId>{store}"), encoding="utf-8")
        return path

    def run_batch(self, **kwargs):
        return build_batch(self.folder, URL, AS_OF, synthetic=True, **kwargs)

    def test_latest_branch_pair_and_other_store(self):
        self.write("Price", "001", "20261228-0800", PRICE)
        self.write("Price", "001", "20261228-0900", PRICE.replace("34.90", "32.00"))
        self.write("Promo", "001", "20261228-0900", PROMO)
        self.write("Price", "002", "20261228-0900", PRICE)
        result = self.run_batch()
        self.assertEqual(result["data_status"], "synthetic_fixture")
        self.assertEqual(len(result["offers"]), 2)
        first, second = result["offers"]
        self.assertEqual(first["product"]["shelf_price_ils"], "32.00")
        self.assertEqual(first["quote"]["estimated_total_ils"], "60.00")
        self.assertIsNone(second["promotion_source"])
        self.assertEqual(second["quote"]["estimated_total_ils"], "69.80")

    def test_stale_future_and_deltas_not_used(self):
        self.write("Price", "001", "20261220-0900", PRICE)
        self.write("Price", "002", "20261228-1300", PRICE)
        (self.folder / "Price0000000000001-001-001-20261228-1000.xml").write_text(PRICE)
        result = self.run_batch()
        self.assertEqual(result["offers"], [])
        self.assertEqual(result["scanned_files"], 2)
        self.assertEqual(len(result["issues"]), 2)

    def test_product_missing_in_newest_no_old_fallback(self):
        self.write("Price", "001", "20261228-0800", PRICE)
        self.write("Price", "001", "20261228-0900", PRICE.replace("7290017088068", "1234567890123"))
        result = self.run_batch()
        self.assertEqual(result["offers"], [])
        self.assertIn("found 0", result["issues"][0]["reason"])

    def test_ambiguous_latest_file_is_excluded(self):
        path = self.write("Price", "001", "20261228-0900", PRICE)
        path.with_suffix(".xml.gz").write_text(PRICE, encoding="utf-8")
        result = self.run_batch()
        self.assertEqual(result["offers"], [])
        self.assertIn("ambiguous", result["issues"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
