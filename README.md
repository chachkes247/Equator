# Equator · קו המשווה
A location-aware grocery basket route-optimization and basket comparison **concept prototype** for Israel.

**Interactive demo:** https://chachkes247.github.io/Equator/ (after GitHub Pages deployment).

Open `index.html` directly in a modern browser, or serve this directory using `python3 -m http.server 8000`.

## Implemented in this prototype
- Responsive Hebrew RTL dashboard
- Persistent shopping list (browser localStorage)
- Add/remove products and adjust quantities
- Neighborhood and distance filters against synthetic branch data
- Compare total basket prices and select a store
- Multi-stop optimization: enumerate eligible branch subsets, assign products to the cheapest selected branch, find shortest modeled round-trip order and choose between minimum cost, minimum time, and balanced score (cost + ₪0.45/min)
- Time and route estimates assume 4.5 km/h walking, five minutes per stop and 0.6 minutes per product; modeled geometry, not real routing
- Schematic, deliberately non-geographic route map and illustrative price-history chart
- Persistent catalog of regularly purchased products from independent stores, with editable in-store prices, quantity, source and last price update date
- Optional separate delivery-platform price and source link, plus Wolt/Mishloha search links; no automatic extraction
- Local-product subtotal and combined basket estimate using in-store prices only. Missing prices are flagged; local-store stops are excluded from modeled routing until location and availability are verified.

The basket-comparison and routing sections use invented retail-chain prices, stores, location coordinates and historic values; local products use user-entered prices. A separate real-retailer snapshot comparison for BabySitter size 4 diapers is described below. No scraping, external API, live map, or server is connected.

## First real-product vertical: BabySitter diapers, size 4

A deliberately separate comparison panel calculates merchandise totals and price per diaper for 1–20 packages using real retailer pages examined on **2026-12-28**. Offers are static observations, not a live feed, branch-level availability or a guaranteed current price. By default, shipping is excluded from the merchandise ranking. The optional delivery mode calculates an estimated final amount from verified published delivery fees/free-shipping thresholds for this product basket only. Unknown shipping costs remain unranked and never count as free. Checkout terms, destination and stock may change the final amount.

| Source | Pack contents | Pack price | Promotion |
| --- | ---: | ---: | --- |
| [Shilav](https://www.shilav.co.il/collections/diapers/products/חיתולי-בייביסיטר-סיפור-ישראלי-מידה-4-40-יח) | 40 | ₪34.90 | 2 for ₪60, online, club members |
| [Manufacturer](https://baby-sitter.co.il/products/חיתולי-בייביסיטר-סטנדרט-סיפורי-ילדים-מידה-4-40-יח) | 40 | ₪35.30 | None recorded |
| [Ecopharm](https://www.ecopharm.co.il/web/?itemid=160099&pagetype=9) | 42 | ₪34.90 | None recorded |

The manufacturer describes its size 4 standard pack as 40 diapers (8–14 kg); retailer listings disagree on contents for barcode 7290017088068. See also [Topharm size 4, 40 units](https://topharm.co.il/בייביסיטר-חיתולים-סיפור-ישראלי-מידה-%E2%81%A64%E2%81%A9-למשקל-%E2%81%A68-14%E2%81%A9-ק%D7%B4ג-40-יחידות/). We therefore track offer-specific package count even when a barcode is matched. No substitution with size 4+.

The calculation uses integer agorot, exact requested pack count, and a conservative maximum of one qualifying pair promotion per basket (repeatability/expiration not verified). The user opts into club eligibility; without it the regular price applies. Higher-quantity scenarios require confirmation with the retailer. The snapshot details and direct source links are separated from simulated shopping routes so no real prices are mixed into synthetic basket calculations.

### Delivery cost estimates

Shilav publishes [₪29 home delivery and free delivery above ₪199](https://www.shilav.co.il/policies/shipping-policy). Ecopharm lists free shipping above ₪399; below that threshold its fee is unknown in this snapshot. The [manufacturer’s shipping policy](https://baby-sitter.co.il/pages/מדיניות-משלוחים) determines shipping at checkout. Exact thresholds are treated conservatively as strictly above the advertised value. No delivery availability or final checkout is verified.

### Real integration path

The Israeli [Consumer Protection and Fair Trade Authority's published price-transparency directory](https://www.gov.il/he/pages/cpfta_prices_regulations) lists official price/promotion feed endpoints, including [Shufersal](https://prices.shufersal.co.il/?page=1) and [Rami Levy](https://www.rami-levy.co.il/he/price-transparency). A next-stage ingestion service should use official published files in accordance with applicable terms, preserve per-store timestamps, identify exact product IDs, independently normalize package quantity, and parse promotions with eligibility, minimum purchase, expiration, redemption caps and combination rules. An experimental [offline feed importer](tools/PRICE_FEED_IMPORT.md) now accepts manually downloaded PriceFull and PromoFull XML/GZIP files, preserves provenance, and calculates conservative single-SKU quantity offers. It is tested on synthetic fixtures, not yet validated on actual retailer XML. Its JSON output can now be opened in the browser comparison panel using the local-file picker. Imported branch offers are kept separate from the observed retail-site offers, with original snapshot timestamps, no unknown shipping/pack counts ranked, and public single-SKU promotions only. A [local multi-branch batch command](tools/PRICE_FEED_IMPORT.md#batch-import) can select the newest full snapshots in a retailer download directory and emit a single browser-readable JSON bundle; stale, future and ambiguous snapshots are flagged. An experimental [official Shufersal directory connector](tools/PRICE_FEED_IMPORT.md#official-directory-probe-experimental) attempts bounded direct downloads of selected full snapshots via public links. Its GitHub Actions probe stores only candidate normalized JSON for review. No automatic public price refresh or live stock claim is implemented. The current static snapshot is not a claim of comprehensive coverage.

## Next milestones
1. Investigate permissions and ingest retailer price-transparency feeds from authorized sources.
2. Normalize products and stores, use geographic coordinates and distance calculations.
3. Store snapshots in a database and compute real price history.
4. Add user-controlled alerts and persistent shopping profiles.
5. Investigate permitted delivery-platform integrations and local-store geography; keep delivery quotes separate from in-store prices.
6. Develop production architecture separately from this standalone demo.

The public showcase must not imply live results or real store coverage before validated integration.

## Tests
The Python feed-import tests run with `python3 -m unittest discover -s tools -p "test_import_price_feed*.py" -v`. Both test suites are configured in GitHub Actions.

Run `node test-demo.cjs` with Node.js and Python 3.10+ (the importer interoperability test generates a temporary synthetic XML fixture). Tests cover modeled basket optimization, filters, persistence, local products, price separation, input escaping, snapshot offer calculations, membership eligibility, promotion limits, exact per-diaper pricing, delivery fees and thresholds, and exclusion of unknown costs from delivered-price rankings, and Python-to-browser import, deduplication, validation and escaping.
