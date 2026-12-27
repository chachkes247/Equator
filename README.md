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

Retail-chain prices, stores, location coordinates and historic values are invented demo data; local products use user-entered prices, with an unpriced, fictional local-bakery example (Pain de Mie). No scraping, external API, live map, or server is connected.

## Next milestones
1. Investigate permissions and ingest retailer price-transparency feeds from authorized sources.
2. Normalize products and stores, use geographic coordinates and distance calculations.
3. Store snapshots in a database and compute real price history.
4. Add user-controlled alerts and persistent shopping profiles.
5. Investigate permitted delivery-platform integrations and local-store geography; keep delivery quotes separate from in-store prices.
6. Develop production architecture separately from this standalone demo.

The public showcase must not imply live results or real store coverage before validated integration.

## Tests
Run `node test-demo.cjs` with Node.js. Tests cover modeled basket optimization, filters, persistence, local products, price separation, and input escaping.
