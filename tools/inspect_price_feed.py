#!/usr/bin/env python3
"""Report only the selected public SKU's source fields, not entire retailer files."""
import argparse
import json
from pathlib import Path
from import_price_feed import BARCODE, elements, field, origin, xml_root

FIELDS = ("ItemCode", "ItemType", "ItemStatus", "ItemName", "ItemNm", "ManufacturerName",
          "UnitQty", "UnitOfMeasure", "Quantity", "QtyInPackage", "ItemPrice",
          "bIsWeighted", "IsWeighted", "Weighted", "PriceUpdateDate")


def inspect(folder, barcode):
    result = []
    for path in sorted(Path(folder).glob("PriceFull*")):
        if not path.is_file() or path.is_symlink():
            continue
        root = xml_root(path)
        source = origin(root, path, "Price")
        matches = [item for item in elements(root, "Item", "Product") if field(item, "ItemCode") == barcode]
        result.append({"source": source, "matches": len(matches), "records": [
            {"fields_present": sorted({child.tag for child in item}),
             "selected_values": {k: field(item, k)[:200] for k in FIELDS if any(c.tag.lower() == k.lower() for c in item)}}
            for item in matches[:3]]})
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--barcode", default=BARCODE)
    args = p.parse_args()
    print(json.dumps(inspect(args.directory, args.barcode), ensure_ascii=False, indent=2))
