# ShopScope

Inventory, point of sale and sales analytics for any retail store, as a multi-store Flask web app on Vercel with a PostgreSQL (Neon) database and a C++ engine for the heavier calculations.

## What it does

- **Sell:** a till for barcode scanners and keyboards (scan or search, `/` to search, F8 hold, F9 pay), category filters, line and whole-sale discounts, tax included in or added to prices, cash, card, mobile wallet and bank transfer, cash received with quick amounts and change, held sales, customers, printable receipts with the store's address and footer. Returns with refund method, sales history with filters and CSV export.
- **Register:** open the till with a float, pay cash in or out, X report during the shift, Z report and over/short when closing.
- **Stock:** catalog with photos, SKUs, barcodes, units and tax rates, stock control (adjustments with reasons, full stock counts, every movement), reorder suggestions from the forecasts, purchase orders (draft, place, receive in parts, close), suppliers and customers with their history.
- **Analytics:** about twenty charts (sales, profit, receipts and units over time, busiest weekday and hour, months, payment methods, staff, categories, receipt sizes, expenses, ABC analysis, stock health, best products and customers) plus each product's sales, stock, forecast and busiest hours over time. Every chart has a table view; product performance downloads as CSV.

## Stack

- Python / Flask with server-rendered Jinja templates and vanilla JavaScript
- SQLAlchemy + Alembic (Flask-Migrate)
- PostgreSQL in production (SQLite works for quick local runs)
- `ssengine`, a C++17 engine in `app/engine/` (see below)
- Gemini for the AI assistant pages

## Local setup

1. Create a virtual environment and install dependencies: `pip install -r requirements.txt`.
2. Create a `.env` with `SECRET_KEY` and `DATABASE_URL` (a PostgreSQL URL; leave it out to use a local SQLite file).
3. Build the C++ engine: `bash scripts/build_engine.sh` (Windows with MinGW-w64: `scripts\build_engine.bat`).
4. Create the tables: `flask --app api.index db upgrade`.
5. Run the app: `flask --app api.index run`, open `/signup` and register a store. You get a store code.
6. Sign in with the store code, your username and your password.

### Settings

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Signs session cookies. Required on Vercel production. |
| `DATABASE_URL` | PostgreSQL connection string. Use Neon's pooled URL on Vercel. |
| `BUSINESS_TIMEZONE` | Time zone given to the first store when the stores migration converts existing data. Each store sets its own afterwards. |
| `CRON_SECRET` | Enables `GET /cron/engine` for scheduled engine runs (see below). |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | AI assistant. |
| `ENABLE_DEMO_LOGIN`, `DEMO_STORE_CODE` | Shows a read-only guest login that opens the store with this code. |

## Stores

Anyone can register a store at `/signup` (store name, type, country, city, currency, time zone, phone, owner account, optional starter categories). The store gets a 6-character **store code**. Everyone at that store signs in with store code + username + password, so two stores can both have a user called `ali`.

Every table except `businesses` has a `business_id`. Separation is enforced twice (`app/tenancy.py`):

1. **In the app.** Each request selects the signed-in user's store. Every ORM query on a store-owned table is filtered to that store automatically, new rows are stamped with it, and writing a row into another store raises an error. With no store selected, queries match nothing.
2. **In PostgreSQL.** Row-level security policies (`store_isolation`) reject other stores' rows, even for hand-written SQL. The app passes the current store with `set_config('app.business_id', ...)` at the start of each transaction. Roles that are superusers or have `BYPASSRLS` skip these policies; `flask --app api.index list-stores` says whether they apply to your database role.

Owners add staff with a temporary password; the staff member must choose their own at first sign-in. Owners can rename the store and change its currency symbol and time zone under **Store Settings**.

Commands:

- `flask --app api.index list-stores`: every store with its code and counts.
- `flask --app api.index create-owner --store-code CODE`: add an owner to a store (for example after a lock-out).

## Deploying

Vercel runs `scripts/build_engine.sh` during the build (`[tool.vercel.scripts]` in `pyproject.toml`), so a C++ compile error fails the deploy instead of failing at runtime.

Database migrations are **not** run automatically, because preview deployments share the production database. After merging a pull request that adds a migration, run it once against Neon:

```
DATABASE_URL=<neon url> flask --app api.index db upgrade
```

## The C++ engine (ssengine)

One binary with one module per sub-command. Every module reads an input file and writes output files; Python stores the results. Pages never wait on the engine for ordinary viewing.

| Module | Command | What it does |
| --- | --- | --- |
| `import` | `ssengine import products\|sales <in.csv> <out.tsv> <errors.txt>` | Parses uploaded CSV (quoted fields, quoted line breaks, CRLF, Excel's BOM), maps header aliases, validates every row and reports all bad rows with line numbers. Excel files are converted to CSV in Python first. |
| `costing` | `ssengine costing <movements.tsv> <out.tsv>` | Replays each product's purchases, sales, returns and adjustments: FIFO cost layers (a linked queue), FIFO cost of goods sold, the weighted average, and how long stock has been on the shelf (0-30, 31-60, 61-90, 90+ days). |
| `wac` | `ssengine wac <in.tsv> <out.tsv> <errors.txt>` | New weighted-average cost for each delivery line (purchases and purchase-order receiving), several lines of one product in a row. |
| `cart` | `ssengine cart <in.tsv> <out.tsv> <errors.txt>` | Prices a sale at the till: line discounts, a whole-cart % or amount discount split across lines (largest remainder, so cents add up), tax included in or added to prices, amount due, cash received and change. Used for the live cart and again at checkout. |
| `shift` | `ssengine shift <in.tsv> <out.tsv> <errors.txt>` | X and Z reports for a till shift: totals per payment method, refunds, cash paid in and out, expected cash in the drawer and the over/short against the count, sales per hour. |
| `analytics` | `ssengine analytics <in.tsv> <out.tsv> <errors.txt>` | Every figure on Analytics, product and customer pages: daily/weekly/monthly series with a 7-day moving average, comparison with the previous period, weekday x hour heatmap, payment, staff, customer and category breakdowns, receipt-size histogram, ABC classes, stock turnover and GMROI, dead and overstocked stock, and per-product demand forecasts (weekday-adjusted exponential smoothing for steady sellers, Croston's method for occasional ones), safety stock, reorder points and suggested order quantities. |

Course concepts covered: arrays (alias and bucket tables, weekday and hour grids), structs, pointers (cost-layer queue, sorting arrays of pointers, `qsort` comparators), enums (exit codes, parse states, movement types, flags, stock statuses, demand patterns), dynamic memory (`DynArray` grows with `new[]`/`delete[]`, layers with `new`/`delete`), loops, if/else, and file handling (`ifstream`/`ofstream`). Money is fixed-point (`long long`, 4 decimals), never `float`. There are no fixed maximum sizes.

The costing module runs from:

- the **Recalculate now** button on Analytics (that store only),
- `flask --app api.index engine-run` (every store, one at a time),
- `GET /cron/engine` (every store) with the header `Authorization: Bearer $CRON_SECRET`. To schedule it on Vercel, set `CRON_SECRET` and add a cron for `/cron/engine` to the project (Vercel's Hobby plan allows one run per day).

Catalog search and simple filters run as SQL in PostgreSQL. The other modules run on request (the till, receiving, reports and analytics pages) with the rows Python fetches, and each module keeps its own types in an anonymous namespace so same-named structs in different modules never collide.

## Analytics rules

- Net sales and cost of goods are net of returns, at the original sale price and the cost snapshot saved on each sale line.
- Stock is valued at cost (selling-price value is shown separately).
- Days are grouped in the store's own time zone, and every figure can be filtered to 7, 30, 90 or 365 days or all time. Times on every page are shown in the store's time zone.
- Turnover and GMROI are per year, scaled up from the chosen period.
- Reorder suggestions cover the supplier lead time (Store settings) plus a 14-day review period, with 95% safety stock.

## Business rules

- Money columns are exact `NUMERIC` (prices and totals 2 decimals, unit costs 4).
- Products are archived, never deleted, so history keeps its references.
- Every stock change goes through `adjust_stock`, which locks the product row; checkout, returns and purchase receiving each commit once.
- Purchase receiving (direct or from a purchase order, in full or in parts) updates the weighted-average cost in the same transaction as the stock.
- Stock adjustments (count, damaged, expired, lost, found, correction) record the reason, who made them and the stock after.
- Sales store the subtotal, discounts, tax, cash received and change; returns store the refund amount and how it was paid back. Both are linked to the open till shift.
- Product photos are resized to WebP (at most 640 px) and stored in the database, so they survive Vercel's read-only filesystem.
- `public/static` is a copy of `app/static` (Vercel serves it from its CDN). `scripts/build_engine.sh` refreshes it on every deploy and a test checks they match.
- The catalog importer **replaces** the store's catalog and clears its sales, returns, purchases, purchase orders, stock adjustments and photos (staff, expenses, suppliers, customers and till shifts are kept; other stores are untouched). It requires a confirmation tick.

## Demo data

`data/demo_catalog.csv` and `data/demo_sales.csv` are a matching demo store: 40 products in 9 categories and 900 receipts over the 150 days up to 14 December 2026. Regenerate them with `python scripts/generate_demo_dataset.py`.

1. Import `data/demo_catalog.csv` under **Import Data → Replace your product database**.
2. Import `data/demo_sales.csv` under **Import Data → Import historical sales**. Stock is not changed, and receipts already imported are skipped.

## Tests

```
bash scripts/build_engine.sh            # optional: tests compile their own copy of the engine
TEST_DATABASE_URL=postgresql://... pytest -q
```

The engine is compiled with AddressSanitizer for the tests, so memory errors and leaks fail them. Tests that need PostgreSQL (stores and isolation, checkout, concurrent checkouts, returns, purchases, analytics) run as a non-superuser role with row-level security on, and are skipped without `TEST_DATABASE_URL`. GitHub Actions runs everything on each pull request (`.github/workflows/tests.yml`).

## AI features

Ask ShopScope and AI Insights are owner-only and read-only. Set `GEMINI_API_KEY` on the server; the key is never sent to the browser. The assistant reads low stock, inventory value (at cost and at selling price), net sales by category and product, expenses and recent purchases.
