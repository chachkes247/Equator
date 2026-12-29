#!/usr/bin/env python3
"""Build one browser-readable comparison bundle from local retailer bulk files."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

from import_price_feed import BARCODE, ISRAEL, import_snapshot, origin, parse_time, xml_root

ID_KEYS = ("chain_id", "subchain_id", "store_id")
MAX_OFFERS = 200
MAX_BUNDLE_BYTES = 1024 * 1024


def build_batch(folder, source_url, as_of, *, barcode=BARCODE, max_age_hours=48, synthetic=False):
    """Use newest validated full snapshots by branch; never infer unavailable prices."""
    parsed_url = urlparse(source_url)
    if parsed_url.scheme != "https" or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        raise ValueError("Use a public HTTPS retailer directory URL")
    if as_of.tzinfo is None or not 1 <= max_age_hours <= 720:
        raise ValueError("Require an aware comparison time and age in 1–720 hours")
    as_of = as_of.astimezone(ISRAEL)
    cutoff = as_of - timedelta(hours=max_age_hours)
    selected = {"Price": {}, "Promo": {}}
    issues = []
    scanned = 0
    for path in sorted(Path(folder).iterdir()):
        match = re.match(r"(Price|Promo)Full", path.name, re.I)
        if not match or not path.is_file() or path.is_symlink():
            continue
        scanned += 1
        kind = match.group(1).title()
        try:
            src = origin(xml_root(path), path, kind)
            published = parse_time(src["published_at"])
            if published > as_of or published < cutoff:
                issues.append({"file": path.name, "reason": "outside comparison freshness window"})
                continue
            branch = tuple(src[k] for k in ID_KEYS)
            previous = selected[kind].get(branch)
            if previous is None or published > previous[0]:
                selected[kind][branch] = (published, path)
            elif published == previous[0]:
                # Duplicate same timestamp: no arbitrary tie between different files.
                selected[kind][branch] = (published, None)
                issues.append({"file": path.name, "reason": "ambiguous duplicate snapshot"})
        except (ValueError, ET.ParseError, OSError) as exc:
            issues.append({"file": path.name, "reason": str(exc)})
    offers = []
    for branch, (_, price) in sorted(selected["Price"].items()):
        if price is None:
            continue
        promo = selected["Promo"].get(branch, (None, None))[1]
        try:
            quote = import_snapshot(price, promo, barcode, as_of, 2, False, source_url, synthetic)
        except (ValueError, ET.ParseError, OSError) as exc:
            issues.append({"file": price.name, "reason": str(exc)})
            continue
        offers.append(quote)
    if len(offers) > MAX_OFFERS:
        raise ValueError(f"Bundle exceeds {MAX_OFFERS} branches; split directory into smaller batches")
    return {"format": "equator-price-batch-v1",
            "data_status": "synthetic_fixture" if synthetic else "downloaded_snapshot_not_live",
            "comparison_at": as_of.isoformat(), "source_url": source_url,
            "max_age_hours": max_age_hours, "scanned_files": scanned,
            "offers": offers, "issues": issues}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="Local full snapshots from one retailer directory")
    p.add_argument("--source-url", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--barcode", default=BARCODE)
    p.add_argument("--max-age-hours", type=int, default=48)
    p.add_argument("--synthetic", action="store_true")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    as_of = parse_time(args.as_of)
    if not as_of or not re.fullmatch(r"\d{13}", args.barcode):
        p.error("Use a date/time and a 13-digit barcode")
    try:
        batch = build_batch(args.directory, args.source_url, as_of, barcode=args.barcode,
                            max_age_hours=args.max_age_hours, synthetic=args.synthetic)
        encoded = json.dumps(batch, ensure_ascii=False, indent=2) + "\n"
        if len(encoded.encode("utf-8")) > MAX_BUNDLE_BYTES:
            raise ValueError("Bundle exceeds browser 1 MB limit; split input directory")
        args.output.write_text(encoded, encoding="utf-8")
    except (ValueError, OSError) as exc:
        p.exit(1, f"Batch failed: {exc}\n")
    print(f"{len(batch['offers'])} branches / {batch['scanned_files']} full files; "
          f"{len(batch['issues'])} observations skipped or flagged.", file=sys.stderr)


if __name__ == "__main__":
    main()
