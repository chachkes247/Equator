# Equator agent guide

Goal: practical Israeli neighborhood shopping basket and cost/time route optimization. Hebrew RTL static demo in index.html; Node tests in test-demo.cjs; Python feed tools in tools/. Keep synthetic route data explicitly separate from verified retailer snapshots. Never imply stock or live prices without evidence.

## Collaboration
Pull latest main; use separate branches and small meaningful commits. Coordinate ownership through GitHub issues/PRs; review each other's diffs. Never force push, commit secrets, raw retailer files or employer code. Run node test-demo.cjs and python3 -m unittest discover -s tools -p 'test_import_price_feed*.py' -v. Report actual results and limitations. Avoid duplicated investigations and unnecessary tool calls.

## Next tasks
- Antigravity candidate: inspect latest Official price-feed probe logs. Official Shufersal downloads succeeded (five files); target barcode 7290017088068 found in two branches, but missing/invalid ItemStatus blocked acceptance. Inspect exact fields via tools/inspect_price_feed.py; validate semantics against official specification before relaxing checks. Add regression tests; no automatic publication of unverified prices.
- UI: integrate real products into a persistent basket model without mixing synthetic prices into totals. Diaper quantity is persisted in state.diaperPacks and synchronized with the basket and comparison. Real diaper prices remain excluded from synthetic route totals; next integrate verified branch offers into a separate real-price route model. Preserve source timestamps, package counts, shipping unknowns and promotion eligibility.
- Later: branch geography, authorized additional feeds, real price history and route optimization.

Read README.md and tools/PRICE_FEED_IMPORT.md for details. Keep this guide current when handing off.
