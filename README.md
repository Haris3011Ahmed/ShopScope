# ShopScope

ShopScope is a web app that runs a small retail shop from one place: the till, the stockroom and the numbers. Any store can sign up and get its own 6-character **store code**. Everyone who works there signs in with that code, their username and their password, and each store only ever sees its own data.

## What it does

- **Sell.** A till that works with barcode scanners and keyboards. Scan or search for products, then add line or whole-sale discounts and tax. Customers can pay by cash, card, mobile wallet or bank transfer, and the till works out the change. Sales can be held and picked up later, and every sale can print a receipt. Returns, customers and a searchable sales history are included.
- **Run the register.** Open a shift with a float, record cash paid in or out, check an X report during the day and close with a Z report that shows whether the drawer is over or short.
- **Keep stock right.** The catalog holds photos, SKUs, barcodes, units and tax rates. Staff can adjust stock with a reason or do a full stock count, and every movement is logged. Purchase orders can be received in parts, and the app tracks suppliers and suggests what to reorder.
- **Understand the business.** About twenty charts cover sales, profit, busiest hours, payment methods, staff, categories, ABC analysis, stock health, best products and customers. Each product also gets a demand forecast. Every chart has a table view, and the figures can be downloaded as CSV.
- **Ask questions.** Owners can ask the AI assistant, Ask ShopScope, about their stock, sales and expenses in plain language.

## How it works

```
Browser ──HTTPS──> Vercel ──> Flask app ──┬──> PostgreSQL (Neon)
                   (CDN for                ├──> C++ engine (ssengine)
                    static files)          └──> Google Gemini
```

1. **Browser.** Pages are HTML built from Jinja templates, styled with CSS and made interactive with plain JavaScript (the till, the barcode scanner and the charts).
2. **Vercel.** It hosts the app. Styles, scripts and fonts are served from its CDN, and the Flask app runs as a Python function. Every push to GitHub builds and deploys automatically.
3. **Flask.** Routes match each web address to a page and check who is signed in. Services hold the shop's rules: prices, stock, permissions and the till.
4. **PostgreSQL on Neon.** All data lives here. Every table carries the store it belongs to, so stores are kept apart twice: once in the app, which filters every query to the signed-in store, and once in the database with row-level security.
5. **C++ engine.** Heavier calculations go to `ssengine`, a C++17 program. Python writes the input to a file, runs the engine, then reads its output file and exit code.
6. **Google Gemini.** It powers the AI assistant. The key stays on the server.

## The C++ engine

`ssengine` is one program with six modules:

| Module | What it does |
| --- | --- |
| `import` | Reads uploaded product and sales CSV files, checks every row and lists the bad ones with line numbers. |
| `costing` | Replays each product's history to work out FIFO cost layers, cost of goods sold, the weighted average and how long stock has sat on the shelf. |
| `wac` | Works out the new weighted-average cost when a delivery arrives. |
| `cart` | Prices a sale at the till: discounts, tax, amount due and change. |
| `shift` | Builds X and Z reports for a register shift. |
| `analytics` | Calculates every figure on the analytics pages, including demand forecasts, reorder points and suggested order quantities. |

The engine uses arrays, structs, pointers, enums, dynamic memory, loops, if/else and file handling. Money is stored as fixed-point whole numbers, never as floating point, so amounts always add up exactly.

## Built with

- **Frontend:** HTML with Jinja2 templates, CSS (light and dark themes), JavaScript
- **Backend:** Python and Flask, SQLAlchemy, Flask-WTF, bcrypt, Pillow
- **Engine:** C++17, compiled with g++
- **Database:** PostgreSQL on Neon, with row-level security
- **Hosting and quality:** Vercel, GitHub Actions and pytest
- **AI:** Google Gemini

## Team

Haris Ahmed, M. Arslan Faisal and Yousaf.
