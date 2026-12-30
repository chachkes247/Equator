#!/usr/bin/env python3
"""Offline import of public Israeli PriceFull/PromoFull XML(GZ) snapshots.

Read a *downloaded* retailer file, not a live API. Fail closed on unsupported promos.
No third-party packages; Python 3.10+.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

ISRAEL = ZoneInfo("Asia/Jerusalem")
MAX_XML_BYTES = 50 * 1024 * 1024
COUNT_UNITS = {"יחידה", "יחידות", "יח'", "יח", "יח׳", "unit", "units", "each", "pcs", "pc", "pieces"}
BUNDLE_TEXT = re.compile(r"""\s*(?P<qty>\d+)\s*(?:יח(?:ידות|ידה|['׳])?\s*)?ב\s*[-–־:]?\s*(?P<total>\d+(?:\.\d{1,2})?)\s*(?:₪|ש"ח|שח)?\s*""")
BARCODE = "7290017088068"


def field(element, *names):
    """Read direct XML fields, case-insensitively, with stripped namespace."""
    wanted = {name.lower() for name in names}
    for child in element:
        if child.tag.lower() in wanted:
            return (child.text or "").strip()
    return ""


def elements(element, *names):
    wanted = {name.lower() for name in names}
    return [x for x in element.iter() if x.tag.lower() in wanted]


def decimal(value):
    try:
        result = Decimal(value)
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def money(value):
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def positive_int(value):
    val = decimal(value)
    return int(val) if val is not None and val > 0 and val == val.to_integral_value() else None


def xml_root(path):
    path = Path(path)
    with path.open("rb") as stream:
        magic = stream.read(2)
    opener = gzip.open if magic == b"\x1f\x8b" else open
    with opener(path, "rb") as stream:
        data = stream.read(MAX_XML_BYTES + 1)
    if len(data) > MAX_XML_BYTES:
        raise ValueError("XML exceeds import limit")
    # NUL stripping also catches UTF-16 and UTF-32 declaration byte patterns.
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", data.replace(b"\0", b""), flags=re.I):
        raise ValueError("DTD/entity declarations are not accepted")
    root = ET.fromstring(data)
    for item in root.iter():
        item.tag = item.tag.rsplit("}", 1)[-1]
    return root


def parse_time(value, hour=""):
    value = value.strip().replace("/", "-")
    if not value:
        return None
    if hour and "T" not in value and " " not in value:
        value += "T" + hour.replace("/", ":")
    if "T" not in value and " " not in value:
        return None  # date-only does not prove an exact active window
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = None
        for fmt in ("%d-%m-%YT%H:%M:%S", "%d-%m-%YT%H:%M", "%d-%m-%Y %H:%M:%S"):
            try:
                parsed = datetime.strptime(value, fmt)
                break
            except ValueError:
                continue
    return parsed.replace(tzinfo=ISRAEL) if parsed and parsed.tzinfo is None else parsed


def snapshot_time(path, kind):
    # Official guidance specifies chain/store; Shufersal also includes subchain.
    # Both forms occur with YYYYMMDD-HHMMSS and YYYYMMDDHHMM timestamps.
    filename = Path(path).name
    match = re.fullmatch(
        rf"{kind}Full(\d+)(?:-(\d+))?-(\d+)-(\d{{8}})-?(\d{{4}}|\d{{6}})\.(?:xml(?:\.gz)?|gz)",
        filename,
        re.I,
    )
    if not match:
        raise ValueError(f"Expected retailer {kind}Full file name (not a delta): {filename}")
    chain, subchain, store, day, clock = match.groups()
    fmt = "%Y%m%d%H%M%S" if len(clock) == 6 else "%Y%m%d%H%M"
    return (chain, subchain, store), datetime.strptime(day + clock, fmt).replace(tzinfo=ISRAEL)


def origin(root, path, kind):
    ids, published = snapshot_time(path, kind)
    header = tuple(field(root, key) for key in ("ChainId", "SubChainId", "StoreId"))
    if not all(x.isdigit() for x in header) or any(
        expected is not None and int(actual) != int(expected)
        for actual, expected in zip(header, ids)
    ):
        raise ValueError("File header and filename disagree on chain, subchain, or store")
    chain, subchain, store = (str(int(value)).zfill(width)
                              for value, width in zip(header, (13, 3, 3)))
    return {"chain_id": chain, "subchain_id": subchain, "store_id": store,
            "file": Path(path).name, "published_at": published.isoformat()}


def pack_count(item):
    quantity = positive_int(field(item, "Quantity"))
    unit = field(item, "UnitQty").lower()
    if not unit:
        unit = field(item, "UnitOfMeasure").lower()
    if unit not in COUNT_UNITS or not quantity or quantity <= 1:
        return None
    # Quantity=1 may mean one selling pack of many diapers, so it's not
    # enough evidence for a per-diaper price. QtyInPackage may describe
    # packaged selling units in some feeds; do not
    # silently multiply or infer it where its meaning conflicts.
    packed = positive_int(field(item, "QtyInPackage"))
    if packed and packed not in (1, quantity):
        return None
    return quantity


def price_item(root, barcode):
    matches = [item for item in elements(root, "Item", "Product") if field(item, "ItemCode") == barcode]
    if len(matches) != 1:
        raise ValueError(f"Expected one record for barcode {barcode}; found {len(matches)}")
    item = matches[0]
    if field(item, "ItemType") != "1":
        raise ValueError("Cannot verify record has manufacturer barcode")
    status = field(item, "ItemStatus")
    # Official price-transparency regulation: 0 = removed, 1 = price update,
    # 2 = newly added item. Both 1 and 2 are eligible in a full snapshot.
    if status not in ("1", "2"):
        raise ValueError("Price record is removed or status unknown (code " +
                         (status if status.isdigit() and len(status) <= 3 else "missing/invalid") + ")")
    price = decimal(field(item, "ItemPrice"))
    if price is None or price <= 0:
        raise ValueError("Missing or invalid shelf price")
    if field(item, "bIsWeighted", "IsWeighted", "Weighted") != "0":
        raise ValueError("Weighted items are not supported")
    updated = parse_time(field(item, "PriceUpdateDate", "PriceUpdateDateTime"))
    count = pack_count(item)
    return {"barcode": barcode, "name": field(item, "ItemName", "ItemNm"),
            "manufacturer": field(item, "ManufacturerName"), "shelf_price_ils": money(price),
            "units_per_pack": count, "unit_price_ils": money(price / count) if count else None,
            "price_updated_at": updated.isoformat() if updated else None,
            "item_status": status, "raw_unit": field(item, "UnitQty", "UnitOfMeasure"), "raw_quantity": field(item, "Quantity"),
            "raw_qty_in_package": field(item, "QtyInPackage")}


def promotion_candidate(promo, barcode, as_of, member):
    """Support one SKU explicitly advertised as N for X with cross-checked fields.

    Unknown conditions are excluded from quotes; no stacking or repeat redemption.
    Both flat and nested variants may be read, but only single-group/item deals.
    """
    items = elements(promo, "PromotionItem")
    if not items:
        items = [record for record in elements(promo, "Item")
                 if field(record, "ItemCode")]
    if not any(field(item, "ItemCode") == barcode for item in items):
        return None
    candidate = {"promotion_id": field(promo, "PromotionId"),
                 "description": field(promo, "PromotionDescription"),
                 "eligibility": "unknown", "status": "excluded"}
    def reject(reason):
        candidate["reason"] = reason
        return candidate
    if len(items) != 1 or len(elements(promo, "Group")) > 1:
        return reject("Multi-SKU or multi-group offer needs manual review")
    item = items[0]
    group = next(iter(elements(promo, "Group")), promo)
    records = [item, group, promo]
    def value(*names):
        values = [field(record, *names) for record in records]
        values = list(dict.fromkeys(v for v in values if v))
        return values[0] if len(values) == 1 else "__conflict__" if values else ""
    if value("IsGiftItem") != "0" or value("ItemType") != "1":
        return reject("Gift or item identity is unspecified/unsupported")
    start = parse_time(field(promo, "PromotionStartDateTime", "PromotionStartDate"),
                       field(promo, "PromotionStartHour"))
    end = parse_time(field(promo, "PromotionEndDateTime", "PromotionEndDate"),
                     field(promo, "PromotionEndHour"))
    if not start or not end or not start <= as_of <= end:
        return reject("Missing exact promotion window, expired, or not yet active")
    candidate.update(active_from=start.isoformat(), active_until=end.isoformat())
    for names in (("MinPurchaseAmnt", "MinPurchaseAmount"),
                  ("AdditionalIsCoupon", "IsCoupon"), ("AdditionalRestrictions", "Restrictions"),
                  ("AdditionalText",), ("PromotionDays",), ("RedemptionLimit",), ("DiscountRate",)):
        val = value(*names)
        if val not in ("", "0", "0.0", "0.00"):
            return reject(f"Unverified restriction: {names[0]}")
    clubs = elements(promo, "ClubId")
    club_values = {str((node.text or "").strip()) for node in clubs}
    if club_values in ({"0"}, {"00"}, {"000"}):
        candidate["eligibility"] = "public"
    elif club_values == {"1"}:
        candidate["eligibility"] = "retailer_club"
    else:
        return reject("Club eligibility is missing or unknown")
    if candidate["eligibility"] == "retailer_club" and not member:
        return reject("Retailer club membership required")
    # For divergent feed dialects, a RewardType ID alone is insufficient.
    # Only one explicit quantity/total description, corroborated by XML fields.
    reward = value("RewardType")
    if reward not in ("1", "2"):
        return reject("Unsupported reward type")
    match = BUNDLE_TEXT.fullmatch(candidate["description"])
    if match is None:
        return reject("Description is not an unconditional explicit N-for-X bundle")
    qty = positive_int(match.group("qty"))
    total = decimal(match.group("total"))
    if qty is None or qty < 2 or total is None or total <= 0:
        return reject("Invalid explicit bundle")
    if positive_int(value("MinQty")) != qty:
        return reject("Structured minimum quantity conflicts with description")
    max_qty_raw = value("MaxQty")
    max_qty = positive_int(max_qty_raw)
    if max_qty_raw not in ("", "0", "0.00") and (max_qty is None or max_qty < qty):
        return reject("Maximum quantity conflicts with bundle")
    discounted = decimal(value("DiscountedPrice"))
    if discounted is None or discounted <= 0 or (discounted != total and discounted * qty != total):
        return reject("Structured discounted price does not corroborate advertised total")
    candidate.update(status="eligible", bundle_packs=qty, bundle_total_ils=money(total),
                     redemption_policy="one bundle only, repetition not verified")
    return candidate


def import_snapshot(price_path, promo_path, barcode, as_of, packs, member, source_url, synthetic):
    if as_of.tzinfo is None or not 1 <= packs <= 100:
        raise ValueError("Comparison timestamp must be timezone-aware and packs must be 1–100")
    as_of = as_of.astimezone(ISRAEL)
    price_root = xml_root(price_path)
    price_origin = origin(price_root, price_path, "Price")
    if datetime.fromisoformat(price_origin["published_at"]) > as_of:
        raise ValueError("Price snapshot is after requested comparison time")
    product = price_item(price_root, barcode)
    regular = Decimal(product["shelf_price_ils"])
    regular_total = regular * packs
    chosen = None
    total = regular_total
    candidates = []
    promo_origin = None
    if promo_path:
        promo_root = xml_root(promo_path)
        promo_origin = origin(promo_root, promo_path, "Promo")
        ids = ("chain_id", "subchain_id", "store_id")
        if any(price_origin[id] != promo_origin[id] for id in ids):
            raise ValueError("Price and promotion files refer to different stores")
        if datetime.fromisoformat(promo_origin["published_at"]) > as_of:
            raise ValueError("Promotion snapshot is after requested comparison time")
        for promo in elements(promo_root, "Promotion"):
            candidate = promotion_candidate(promo, barcode, as_of, member)
            if candidate is None:
                continue
            candidates.append(candidate)
            if candidate["status"] != "eligible" or packs < candidate["bundle_packs"]:
                continue
            quote = Decimal(candidate["bundle_total_ils"]) + regular * (packs - candidate["bundle_packs"])
            if quote < total:
                total, chosen = quote, candidate["promotion_id"]
    units = product["units_per_pack"] * packs if product["units_per_pack"] else None
    return {
        "data_status": "synthetic_fixture" if synthetic else "downloaded_snapshot_not_live",
        "source_url": source_url, "comparison_at": as_of.isoformat(),
        "price_source": price_origin, "promotion_source": promo_origin,
        "product": product, "promotions": candidates,
        "quote": {"packs": packs, "units": units, "regular_total_ils": money(regular_total),
                  "estimated_total_ils": money(total), "unit_price_ils": money(total / units) if units else None,
                  "promotion_id": chosen, "retailer_club_member": member,
                  "shipping_included": False, "stock_verified": False},
        "limitations": ["Full snapshots only; later price/promo update files are not merged",
                        "Not a live price or inventory check; verify store/checkout",
                        "No cross-SKU bundles, coupon, discount stacking or repeat promotion redemption"],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("price", type=Path)
    p.add_argument("--promo", type=Path)
    p.add_argument("--barcode", default=BARCODE)
    p.add_argument("--packs", type=int, default=2)
    p.add_argument("--club-member", action="store_true")
    p.add_argument("--source-url", required=True, help="Retailer directory/source page")
    p.add_argument("--as-of", required=True, help="ISO comparison timestamp (Israel time if no offset)")
    p.add_argument("--synthetic", action="store_true", help="Label synthetic test fixture explicitly")
    p.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    if not re.fullmatch(r"\d{13}", args.barcode) or not 1 <= args.packs <= 100:
        p.error("barcode must contain 13 digits and packs must be 1–100")
    as_of = parse_time(args.as_of)
    if as_of is None:
        p.error("as-of must include a date and time")
    try:
        result = import_snapshot(args.price, args.promo, args.barcode, as_of, args.packs,
                                 args.club_member, args.source_url, args.synthetic)
    except (ValueError, ET.ParseError, OSError) as e:
        p.exit(1, f"Import failed: {e}\n")
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    else:
        sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
