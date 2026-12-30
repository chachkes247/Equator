"""Network-free tests of the limited public Shufersal connector."""
import gzip
import tempfile
import unittest
from pathlib import Path

from fetch_shufersal import BLOB, DIRECTORY, download, select_links
from test_import_price_feed import AS_OF, PRICE

PAGE = f"https://{DIRECTORY}/?page=5"
NAME = "PriceFull7290027600007-001-117-20261228-090000.gz"
LINK = f"https://{BLOB}/pricefull/{NAME}?sig=TEST&amp;sp=r"
HTML = f'<a href="{LINK}">download</a>'


class TestFetch(unittest.TestCase):
    def test_exact_brand_branch_full_link(self):
        links = select_links(HTML, {(1, 117)}, AS_OF)
        self.assertEqual(links[(1, 117, "Price")][1], NAME)
        self.assertIn("&sp=r", links[(1, 117, "Price")][2])
        self.assertFalse(select_links(HTML, {(1, 118)}, AS_OF))
        self.assertFalse(select_links(HTML.replace(BLOB, "example.com"), {(1, 117)}, AS_OF))
        self.assertFalse(select_links(HTML.replace("20261228", "20261220"), {(1, 117)}, AS_OF))

    def test_download_local_only(self):
        def fetcher(url, host):
            return HTML.encode() if host == DIRECTORY else gzip.compress(PRICE.encode())
        with tempfile.TemporaryDirectory() as folder:
            files = download([PAGE], {(1, 117)}, folder, AS_OF, fetcher)
            self.assertEqual(files, [NAME])
            self.assertEqual(gzip.decompress((Path(folder) / NAME).read_bytes()), PRICE.encode())

    def test_non_gzip_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "not GZIP"):
                download([PAGE], {(1, 117)}, folder, AS_OF,
                         lambda url, host: HTML.encode() if host == DIRECTORY else b"error")

    def test_inspection_reports_only_requested_sku(self):
        from inspect_price_feed import inspect
        from test_import_price_feed import BARCODE
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "PriceFull0000000000001-001-001-20261228-0900.xml"
            path.write_text(PRICE, encoding="utf-8")
            result = inspect(folder, BARCODE)
            self.assertEqual(result[0]["matches"], 1)
            self.assertEqual(result[0]["records"][0]["selected_values"]["ItemStatus"], "1")
            self.assertEqual(inspect(folder, "1234567890123")[0]["records"], [])
