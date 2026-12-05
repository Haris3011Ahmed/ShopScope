# ShopScope backend: foundation

This folder is the shared base that every backend module (auth, users, inventory,
purchases, costing, sales, returns, expenses) is built on. Run every command below
from inside this `backend` folder, in the VS Code terminal or PowerShell.

## One-time setup

1. Install the libraries (uv creates the project's private Python environment for you):

       uv add "fastapi[standard]" "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings
       uv add --dev pytest pytest-asyncio httpx ruff

2. Create your settings file, then open `.env` and replace YOUR_PASSWORD (two places)
   with your postgres password:

       copy .env.example .env

3. Create the tables in the real database (run the first command once, the second
   whenever there is a new migration):

       uv run alembic revision --autogenerate -m "initial tables"
       uv run alembic upgrade head

   To check, open SQL Shell (psql), type `\c shopscope` then `\dt`.
   You should see users, categories, products, purchases, sales, sale_items,
   returns, return_items and expenses.

## Everyday commands

    uv run pytest -v                       # run all tests (expect 6 passed)
    uv run ruff check app tests            # style check (add --fix to auto-fix)
    uv run fastapi dev app/main.py         # start the server

With the server running, open http://127.0.0.1:8000/docs in a browser. That page
lists every route and lets you try them with buttons.

## What each file is for

| File | Purpose |
|---|---|
| `app/main.py` | The app's front door. Every module's router gets plugged in here. |
| `app/core/config.py` | Reads `.env` (database address, secrets). Import `settings` from here. |
| `app/core/database.py` | Connects to PostgreSQL. Everyone imports `get_db` from here. |
| `app/models/` | One Python class per table (the locked shared data model). |
| `migrations/` | Alembic: version history of the database structure. |
| `tests/conftest.py` | Test setup: a separate test database, wiped between tests. |
| `.env` | Your private settings. Never share it or commit it. |

## Rules for everyone (so our modules fit together)

1. Never create your own database engine, session or models. Import from `app/core` and `app/models`.
2. `get_db` never commits. The service function commits once at the very end of the job.
   If anything fails before that, everything in the request is undone automatically.
3. Every route is `async def`, every database call uses `await`.
4. Money is `float` for now, matching the shared spec (see DECISIONS.md, item 7).
5. To change a table: edit the model, then `uv run alembic revision --autogenerate -m "what changed"`
   and `uv run alembic upgrade head`. Tell the team, because everyone must run the migration.

## Things added to the shared spec (additive, nothing removed)

* A role check on users, and "not negative" checks on stock, prices and quantities
  (so the database itself refuses bad data even if some code has a bug).
* `Sale.cashier`, `Sale.items`, `SaleItem.product`, `Return.items`, `Product.category`
  relationships, which add no columns.
* New library `pydantic-settings` (reads `.env`). It is not in TECH-STACK.md, so this
  is flagged for the team.
