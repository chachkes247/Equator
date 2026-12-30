"""Synthetic fixtures only, no retailer data or actual prices."""
import gzip
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from import_price_feed import BARCODE, ISRAEL, import_snapshot

HEADER = "<ChainId>0000000000001</ChainId><SubChainId>001</SubChainId><StoreId>001</StoreId>"
PRICE = f"""<Root>{HEADER}<Items><Item>
<ItemCode>{BARCODE}</ItemCode><ItemType>1</ItemType><ItemStatus>1</ItemStatus>
<ItemName>TEST ONLY BabySitter 4</ItemName><ManufacturerName>TEST ONLY</ManufacturerName>
<UnitQty>יחידות</UnitQty><Quantity>40</Quantity><QtyInPackage>1</QtyInPackage>
<ItemPrice>34.90</ItemPrice><bIsWeighted>0</bIsWeighted>
<PriceUpdateDate>2026-12-28 08:00:00</PriceUpdateDate></Item></Items></Root>"""
PROMO = f"""<Root>{HEADER}<Promotions><Promotion>
<PromotionId>TEST-1</PromotionId><PromotionDescription>2 ב-60 ₪</PromotionDescription>
<PromotionStartDate>2026-12-28</PromotionStartDate><PromotionStartHour>08:00:00</PromotionStartHour>
<PromotionEndDate>2026-12-30</PromotionEndDate><PromotionEndHour>23:59:00</PromotionEndHour>
<RewardType>1</RewardType><MinQty>2</MinQty><DiscountedPrice>60</DiscountedPrice>
<Clubs><ClubId>0</ClubId></Clubs>
<PromotionItems><PromotionItem><ItemCode>{BARCODE}</ItemCode><ItemType>1</ItemType>
<IsGiftItem>0</IsGiftItem></PromotionItem></PromotionItems>
</Promotion></Promotions></Root>"""
AS_OF = datetime(2026, 12, 28, 12, tzinfo=ISRAEL)


class TestImport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.price = self.folder / "PriceFull0000000000001-001-001-20261228-090000.xml"
        self.promo = self.folder / "PromoFull0000000000001-001-001-20261228-0900.gz"
        self.write(PRICE, PROMO)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, price, promo):
        self.price.write_text(price, encoding="utf-8")
        with gzip.open(self.promo, "wt", encoding="utf-8") as f:
            f.write(promo)

    def imported(self, packs=2, member=False, promo=True):
        return import_snapshot(self.price, self.promo if promo else None, BARCODE,
                               AS_OF, packs, member, "https://example.invalid/TEST", True)

    def test_two_pack_offer(self):
        result = self.imported()
        self.assertEqual(result["data_status"], "synthetic_fixture")
        self.assertEqual(result["product"]["units_per_pack"], 40)
        self.assertEqual(result["quote"]["estimated_total_ils"], "60.00")
        self.assertEqual(result["quote"]["unit_price_ils"], "0.75")
        self.assertEqual(result["quote"]["units"], 80)
        self.assertEqual(result["promotion_source"]["published_at"], "2026-12-28T09:00:00+02:00")
        self.assertEqual(result["quote"]["promotion_id"], "TEST-1")

    def test_regular_and_a_single_pack(self):
        self.assertEqual(self.imported(promo=False)["quote"]["estimated_total_ils"], "69.80")
        self.assertEqual(self.imported(packs=1)["quote"]["estimated_total_ils"], "34.90")

    def test_no_unverified_repeat_redemption(self):
        self.assertEqual(self.imported(packs=4)["quote"]["estimated_total_ils"], "129.80")

    def test_club_deal(self):
        self.write(PRICE, PROMO.replace("<ClubId>0", "<ClubId>1"))
        self.assertEqual(self.imported()["quote"]["estimated_total_ils"], "69.80")
        self.assertEqual(self.imported(member=True)["quote"]["estimated_total_ils"], "60.00")

    def test_unknown_semantics_are_excluded(self):
        mutations = [
            ("<ClubId>0", "<ClubId>42"),
            ("<RewardType>1", "<RewardType>999"),
            ("<DiscountedPrice>60", "<DiscountedPrice>55"),
            ("<MinQty>2", "<MinQty>3"),
            ("<PromotionDescription>2 ב-60 ₪", "<PromotionDescription>2 ב-60 ₪ בקנייה מעל 200"),
            ("<RewardType>1", "<AdditionalIsCoupon>1</AdditionalIsCoupon><RewardType>1"),
            ("<PromotionEndDate>2026-12-30", "<PromotionEndDate>2026-12-27"),
            ("<IsGiftItem>0", "<IsGiftItem>1"),
        ]
        for old, new in mutations:
            with self.subTest(new=new):
                self.write(PRICE, PROMO.replace(old, new))
                result = self.imported(member=True)
                self.assertEqual(result["quote"]["estimated_total_ils"], "69.80")
                self.assertEqual(result["promotions"][0]["status"], "excluded")

    def test_missing_quantity_does_not_guess_units(self):
        self.write(PRICE.replace("<Quantity>40</Quantity>", ""), PROMO)
        self.assertIsNone(self.imported()["quote"]["unit_price_ils"])

    def test_one_selling_unit_does_not_prove_one_diaper(self):
        self.write(PRICE.replace("<Quantity>40", "<Quantity>1").replace("יחידות", "יחידה"), PROMO)
        self.assertIsNone(self.imported()["product"]["units_per_pack"])
        self.assertIsNone(self.imported()["quote"]["unit_price_ils"])

    def test_unknown_item_status_rejected(self):
        self.write(PRICE.replace("<ItemStatus>1", "<ItemStatus>9"), PROMO)
        with self.assertRaisesRegex(ValueError, "status unknown"):
            self.imported()

    def test_added_item_status_is_valid(self):
        self.write(PRICE.replace("<ItemStatus>1", "<ItemStatus>2"), PROMO)
        self.assertEqual(self.imported()["product"]["item_status"], "2")
        self.assertEqual(self.imported()["quote"]["estimated_total_ils"], "60.00")

    def test_removed_item_status_is_rejected(self):
        self.write(PRICE.replace("<ItemStatus>1", "<ItemStatus>0"), PROMO)
        with self.assertRaisesRegex(ValueError, "code 0"):
            self.imported()

    def test_official_weighted_alias(self):
        self.write(PRICE.replace("bIsWeighted", "Weighted"), PROMO)
        self.assertEqual(self.imported()["product"]["shelf_price_ils"], "34.90")

    def test_quantity_is_from_feed_not_hardcoded(self):
        self.write(PRICE.replace("<Quantity>40", "<Quantity>42"), PROMO)
        self.assertEqual(self.imported()["quote"]["units"], 84)

    def test_nested_group_per_pack_discounted_price(self):
        promo = PROMO.replace("<MinQty>2</MinQty><DiscountedPrice>60</DiscountedPrice>", "")
        promo = promo.replace("<PromotionItems>", "<Group><MinQty>2</MinQty><DiscountedPrice>30</DiscountedPrice><PromotionItems>")
        promo = promo.replace("</PromotionItems>", "</PromotionItems></Group>")
        self.write(PRICE, promo)
        self.assertEqual(self.imported()["quote"]["estimated_total_ils"], "60.00")

    def test_wrong_store_header(self):
        self.write(PRICE, PROMO.replace("<StoreId>001", "<StoreId>002"))
        with self.assertRaisesRegex(ValueError, "header and filename"):
            self.imported()

    def test_wrong_store_files(self):
        self.promo = self.folder / "PromoFull0000000000001-001-002-20261228-0900.gz"
        self.write(PRICE, PROMO.replace("<StoreId>001", "<StoreId>002"))
        with self.assertRaisesRegex(ValueError, "different stores"):
            self.imported()

    def test_snapshot_after_comparison_time(self):
        self.price = self.folder / "PriceFull0000000000001-001-001-20261228-1300.xml"
        self.write(PRICE, PROMO)
        with self.assertRaisesRegex(ValueError, "after requested"):
            self.imported()

    def test_two_id_filename_uses_header_subchain(self):
        self.price = self.folder / "PriceFull0000000000001-001-202612280900.xml"
        self.write(PRICE, PROMO)
        result = self.imported()
        self.assertEqual(result["price_source"]["subchain_id"], "001")
        self.assertEqual(result["quote"]["estimated_total_ils"], "60.00")

    def test_header_ids_normalize_padding(self):
        self.price = self.folder / "PriceFull1-1-1-20261228-0900.xml"
        self.write(PRICE.replace("<ChainId>0000000000001", "<ChainId>1")
                        .replace("<SubChainId>001", "<SubChainId>1")
                        .replace("<StoreId>001", "<StoreId>1"), PROMO)
        self.assertEqual(self.imported()["price_source"]["chain_id"], "0000000000001")

    def test_two_id_filename_wrong_store_rejected(self):
        self.price = self.folder / "PriceFull0000000000001-002-202612280900.xml"
        self.write(PRICE, PROMO)
        with self.assertRaisesRegex(ValueError, "header and filename"):
            self.imported()

    def test_delta_rejected(self):
        self.price = self.folder / "Price0000000000001-001-001-20261228-0900.xml"
        self.write(PRICE, PROMO)
        with self.assertRaisesRegex(ValueError, "not a delta"):
            self.imported()

    def test_unsafe_xml_rejected(self):
        self.write('<!DOCTYPE Root [<!ENTITY e "a">]>' + PRICE, PROMO)
        with self.assertRaisesRegex(ValueError, "DTD"):
            self.imported()


if __name__ == "__main__":
    unittest.main()
