# ShopScope Flask Migration

This is the incremental Flask/Jinja migration workspace for ShopScope. The original React frontend and original backend projects remain preserved in `legacy/` as the visual and behavioral reference.

## Stack
- Python / Flask
- Jinja2 templates
- HTML, original CSS, and vanilla JavaScript
- SQLAlchemy + Alembic
- PostgreSQL for deployment (SQLite is available for local smoke testing)
- Gemini integration to be consolidated into the unified application

## Local setup
1. Create and activate a Python virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and configure `SECRET_KEY` and `DATABASE_URL`.
4. Run database migrations: `flask --app app.py db upgrade`.
5. Start the development server: `flask --app app.py run`.

## Migrated modules
- `/inventory`: catalog listing, search, category and low-stock filters, product creation/editing, product archival, and category creation.
- `/purchases`: purchase receiving and purchase history. Receiving stock uses the shared row-locking stock service and weighted-average costing service.

Both pages are server-rendered with Jinja and use the preserved CSS design system. The React project is retained only as a reference; it is not required to run these migrated pages.

## Important business rules
- Product archival is a soft delete so historical transactions retain their product references.
- Stock quantity cannot be edited on an existing product form.
- Stock changes from purchase receiving use `adjust_stock`, which locks the product row and leaves the transaction commit to the purchase service.
- Purchase receiving and weighted-average cost updates commit together.

## Deployment
`vercel.json` points requests to the Flask Python function. Use a hosted PostgreSQL database and external object storage for persistent uploads. Do not rely on the function filesystem for durable user uploads or application data.

See `MIGRATION_STATUS.md` for the current scope and remaining work. See `CONTRIBUTORS.md` for agreed module attribution.


## Stage 4 additions

The unified Flask application now includes owner analytics, expense tracking, staff administration, appearance preferences compatible with the original Zustand localStorage key, and the original CSV/XLSX catalog importer. See `MIGRATION_STATUS.md` for migration boundaries and outstanding verification.

## Important Stage 4 behavior

- Analytics uses the `unit_cost` snapshot saved on each sale line to calculate historical cost of goods sold. This avoids retroactively changing profit when a product's weighted-average cost changes.
- The catalog importer intentionally follows the original importer contract: it replaces categories/products and clears product-linked purchases, sales and returns, while preserving staff accounts and expenses. It requires an explicit confirmation checkbox.
- Appearance preferences use the original `shopscope2-appearance` localStorage key and the original canvas and typography IDs.
- The importer accepts CSV and XLSX, uses the original parser and is limited to 10 MB and 10,000 products.

The app still needs a real dependency-installed runtime test and a browser visual comparison before production use.


## Gemini AI features

The Flask app now serves the original owner-only Ask ShopScope and Future Projections modules. Configure `GEMINI_API_KEY` in the server environment (and optionally `GEMINI_MODEL`, defaulting to `gemini-3.5-flash-lite`). The key is read only on the server and is never sent to the browser.

Ask ShopScope uses an ephemeral in-page conversation, capped to the latest 20 history messages. Gemini can call five read-only store-data functions backed directly by the consolidated Flask database: low stock, inventory value, sales summary, expense summary, and purchase history. The nine projection topics generate structured JSON insights from the same store snapshot. These AI endpoints are owner-only and do not perform store mutations.

For local development, copy `.env.example` to `.env`, set a strong `SECRET_KEY`, configure your PostgreSQL `DATABASE_URL`, and add your Gemini API key. AI requests return a clear configuration error when the key is missing.


## C++ Product Pair Insights

ShopScope includes a C++17 pairwise market-basket engine at `app/cpp/market_basket.cpp`. It reads historical receipt/product rows from Flask and counts product co-occurrences; Flask calculates support, directional confidence, and lift. No database migration is required.

On Windows, install a C++17 compiler such as MinGW-w64, add `g++` to PATH, and run `scripts\build_market_basket.bat` from the project root. On Linux/macOS with g++, run `bash scripts/build_market_basket.sh`. The Flask service can also compile the engine automatically when `g++` is available.

### Demo data

`data/demo_catalog.csv` and `data/demo_sales.csv` are a matching demo store: 40 products in 9 categories and 900 receipts over the 150 days up to 14 December 2026, with common product pairs (bread and butter, tea and milk, chips and cola and so on). Regenerate them with `python scripts/generate_demo_dataset.py`.

1. Import `data/demo_catalog.csv` on **Import Data**. This replaces the catalog and clears existing sales, returns and purchases.
2. Import `data/demo_sales.csv` on **Product Pair Insights → Import historical sales**. Sales are added without changing stock. Receipts already imported are skipped, so uploading the file twice does not double the data. Unknown cashier usernames are attributed to the owner running the import.

To build sales from your own live catalog instead, run `python scripts/generate_demo_sales.py --receipts 240` and import `data/demo_sales_import.csv` the same way.
