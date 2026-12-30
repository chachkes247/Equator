# Experimental offline price-transparency importer

This is an opt-in Python 3.10+ command-line tool for importing manually downloaded Israeli retailer price-transparency files. It does not scrape price-comparison websites, fetch network data, or upload data to the browser demo. The browser can open the locally generated JSON result. It has been tested against **synthetic** fixtures only; the real-world retailer dialect still needs validation against actual downloads.

## Sources

- [Israel Consumer Protection and Fair Trade Authority: price-transparency regulations and retailer links](https://www.gov.il/he/pages/cpfta_prices_regulations)
- [Shufersal's official price-transparency file directory](https://prices.shufersal.co.il/)
- [Authority XML format guidance, published by the Federation of Israeli Chambers of Commerce (PDF, Hebrew)](https://www.chamber.org.il/media/148016/1002.pdf)
- [Price-transparency regulations, including field/code table (PDF, Hebrew)](https://www.chamber.org.il/media/147842/7442.pdf)

The Shufersal file directory was confirmed accessible and displaying file listings on 2026-12-28; the actual XML/GZ contents have not been verified. This tool intentionally does not fetch from it automatically.

## Try it

1. Start at a retailer's official price-transparency directory. Manually download `PriceFull` and optionally `PromoFull` files from the same chain, subchain, and branch. Keep their original filenames.
2. Run from the repository root, substituting the actual downloaded filenames and comparison date/time below. The filenames and chain/store IDs in this example are **illustrative placeholders**:

```sh
python3 tools/import_price_feed.py \
  PriceFull0000000000001-001-001-20261228-0900.gz \
  --promo PromoFull0000000000001-001-001-20261228-0900.gz \
  --as-of '2026-12-28T12:00:00+02:00' \
  --barcode 7290017088068 --packs 2 \
  --source-url https://prices.shufersal.co.il/ --output quote.json
```

The default barcode is a candidate BabySitter size-4 SKU (EAN 7290017088068). Verify the displayed product name and package count against the actual physical product. Do not equate all size-4 packs; the importer uses the feed's own explicit multi-unit count (subject to consistent package metadata) or leaves unit price empty. Quantity=1 with unit 'יחידה' may mean one selling pack, not one diaper, and is treated as unknown. Prices are in ILS. Use the explicit `--club-member` option only if the shopper qualifies for retailer-club offers. For synthetic files, always use `--synthetic`.

The JSON contains source filename, chain/subchain/branch ID, file publication timestamp, item update timestamp when available, barcode/name, regular pack price, number of units per pack when reliably available, promotion eligibility and exclusion reason, and an estimated basket total and per-unit price.

## Compare in the browser

Open `index.html` (or the GitHub Pages demo), expand the experimental price-feed import under the diaper comparison, and select one or more JSON outputs. The browser reads the files locally, validates the candidate barcode and provenance, keeps the newest imported branch snapshot, and recalculates totals for 1–20 packs. The imported section is separate from the existing manually observed retailer offers; it does not assert live prices. Unknown package counts or shipping fees are never ranked as zero. Synthetic-labeled files are rejected, and retailer-specific club deals are excluded because the existing club checkbox applies only to Shilav. Promotion timestamps are shown relative to the import comparison time, not verified current checkout terms. Clear the imported offers to remove them from the session. No automatic persistence or upload.

## Batch import

Place downloaded full-price and full-promotion files from a single official retailer directory into one local folder. Generate one comparison document for all eligible branches:

```sh
python3 tools/build_price_batch.py ./downloads \
  --source-url https://prices.shufersal.co.il/ \
  --as-of '2026-12-29T18:00:00+02:00' --max-age-hours 48 \
  --output price-batch.json
```

The batch chooses the latest valid full snapshot per branch within the specified age window, pairs only matching branch promotions, ignores incremental files, excludes ambiguous duplicates, reports skipped files and missing products, and never falls back to an older valid price when the selected newer valid full file lacks the requested barcode. Malformed files are flagged; they may leave an older valid snapshot as the latest available. The report is not a comprehensive inventory or live-price guarantee; inspect the issues and publication dates before use. Open the bundle in the same browser file picker. Maximum 200 offers and 1 MB; split large directories. The browser refuses explicit synthetic data, even inside a batch. Real-world compatibility remains unverified. Keep raw files and generated output outside Git.

## Conservative scope

- Local XML and GZIP only; a consistent full-snapshot filename and file header are required. Recognizes both the authority-recommended chain/store filename and Shufersal’s chain/subchain/store variant. In both cases the XML header must identify all three IDs; missing filename subchain is resolved from the header. Retailer-specific variants may still need adapters.
- Item status 1 (price update) and 2 (new item) are accepted under the published regulation; 0 (removed) and unknown codes are excluded. Later incremental files are not merged. A snapshot is not necessarily the price currently in effect. Stock and delivery cost are not verified.
- Single-SKU, single-group, quantity deals only. Requires an unambiguous Hebrew N-for-X description (e.g. `2 ב-60 ₪`) matching XML quantity and discounted price, an exact active time window, supported reward type and explicit public/retailer-club eligibility. A missing or unclear field excludes the promotion. This strict subset will omit otherwise legitimate promotions.
- A single bundle redemption may be applied, with additional packs at shelf price. No assumption that the offer repeats, no discount stacking, multi-product sets, coupon or spending threshold logic.
- No retailer data files, credentials or fictional market prices are included.

## Tests

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools -p 'test_import_price_feed*.py' -v
```

The tests generate temporary synthetic fixtures, including fabricated prices/branch IDs and an intentionally explicit fixture label. They cover two-pack arithmetic, package counts, club membership, expiration, incompatible or insufficient promotion metadata, GZIP, timestamp and branch mismatches, deltas, XML declaration rejection, and conservative repeat-redemption handling.

## Official directory probe (experimental)

The Shufersal connector reads only explicit HTTPS download links listed by the official
transparency website and downloads a bounded selection of recent full snapshots. It
refuses other hosts, redirects, unexpected files and oversized responses; temporary
signed links are not stored or logged. Example:

```sh
python3 tools/fetch_shufersal.py \
  --directory 'https://prices.shufersal.co.il/?page=5&sort=Branch&sortdir=ASC&storeId=124' \
  --branch 1:117 --output ./downloads
```

Run the batch command afterwards. The listing page may change, access can fail, and
the barcode may not be available at the selected branches. The read-only GitHub Actions
**Official price-feed probe** tests three explicitly selected branches on two observed
listing pages and retains only normalized candidate JSON for review. No raw retailer
files are published; no candidate is automatically presented as a verified live price.
The connector's unit tests use synthetic HTML and GZIP fixtures; real feed compatibility
requires a successful probe and inspection.
