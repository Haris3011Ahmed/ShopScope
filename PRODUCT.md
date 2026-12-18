# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Primary: store workers (cashiers and stock staff) using ShopScope on laptops or desktop monitors during the working day, at the counter and in the back office. Secondary: store owners who manage staff, settings, purchases, expenses and review analytics. Phones are not the main device.

## Product Purpose
ShopScope is inventory management, point of sale (till) and sales analytics for any retail store, offered as a multi-store web app: anyone can register a store and staff sign in with store code, username and password. It is a university course project, but it must be genuinely usable by real shops, not a demo.

## Positioning
A single, self-serve tool that combines the till, stock control and analytics for small general retail, with a C++ engine (`ssengine`) doing heavier calculations (forecasting, classification, FIFO costing, anomaly detection, CSV import validation, Z reports).

## Operating Context
Used through a working shift: ringing up sales at the POS, handling returns, receiving purchases, editing the catalog, logging expenses, managing staff, and checking analytics and projections. Server-rendered Flask/Jinja pages with vanilla JavaScript, deployed on Vercel with a Neon PostgreSQL database.

## Capabilities and Constraints
- Existing pages: POS, receipts, returns, inventory/catalog, product form, purchases, expenses, staff, store settings, analytics, projections, CSV importer, AI assistant (ask), password change, appearance.
- Multi-store separation is enforced in the app and with Postgres row-level security; every store-owned table has `business_id`.
- C++ is a course requirement: the engine must show arrays, structs, pointers, enums, dynamic memory, loops, if/else and file handling. The owner wants as much work as sensible moved from Python to C++.
- Repository guardrail (AGENTS.md): do not redesign, restyle, simplify or remove existing frontend features unless the owner asks.
- Undecided: none recorded yet.

## Brand Commitments
- Name: ShopScope, with the existing logo (`app/static/images/shopscope-logo.svg`). Keep the current look.
- The owner asked (Dec 2026) to drop the "AI" badge after the ShopScope name in the sidebar.

## Evidence on Hand
Demo data in `data/demo_catalog.csv`, `data/demo_sales.csv` and `data/demo_sales_import.csv`. No testimonials, pricing or customer claims exist; do not invent any.

## Product Principles
1. Fast and clear for workers on a shift: common tasks take few steps and are easy to scan.
2. Real-world usable, not just a course demo: features behave the way shops expect.
3. Keep what exists: refine and extend rather than replace.
4. Consistency across pages: the same patterns, labels and behaviour everywhere.
