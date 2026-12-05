# BACKEND_AGENT_GUIDE.md — operational API

Practical guide for coding agents working in **`haris-sales-operations-backend/`** or
**`yousuf-catalog-procurement/`**.

Both projects run the same FastAPI + SQLAlchemy code base. `haris-...` also ships the CSV/XLSX
importer and a Vercel entry point; `yousuf-...` is the catalog/procurement copy without the
importer. Everything below applies to both unless a section says otherwise.

Read this whole file before editing. Repository-wide rules are in [`AGENTS.md`](AGENTS.md).

---

## 0. The short version

- **Stack:** Python 3.12+, FastAPI, SQLAlchemy 2 async, asyncpg, Alembic, Pydantic v2,
  passlib/bcrypt, Authlib JWT, Ruff, Pytest.
- **Database:** PostgreSQL (`shopscope` local, `shopscope_test` for tests). Money is `float`.
- **Run from the project directory** (never the repo root) — `settings` reads `.env` relative to
  the current working directory.
- **Transaction rule:** the dependency opens a session and never commits. The service commits
  **once** at the end. Do not commit inside helpers.
- **Stock rule:** only `app/transactions/stock_manager.py` may change `Product.stock_quantity`.
- **The gate:** `uv run pytest -v` and `uv run ruff check app tests` must pass.
- **Schema changes must be mirrored in the twin backend** (same Alembic revision chain, same
  `shopscope` database).

---

## 1. Commands

Run from `haris-sales-operations-backend/` or `yousuf-catalog-procurement/`:

| Command | Use |
| --- | --- |
| `Copy-Item .env.example .env` | First-time environment file (edit credentials). |
| `uv sync --all-groups` | Install runtime + dev dependencies into `.venv`. |
| `uv run alembic upgrade head` | Apply migrations. |
| `uv run alembic revision --autogenerate -m "message"` | Create a migration from model changes. |
| `uv run fastapi dev app/main.py` | Dev server on `http://localhost:8000`. |
| `uv run pytest -v` | Full test suite. |
| `uv run pytest -v tests/test_sales.py` | One file. |
| `uv run ruff check app tests` | Lint (line length 100; `E,F,I,B`). |
| `uv run ruff check --fix app tests` | Safe auto-fixes. |

`.env` keys (`app/core/config.py`):

```dotenv
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/shopscope
TEST_DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/shopscope_test
JWT_SECRET=long-random-string
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
UPLOAD_DIR=uploads
```

`TEST_DATABASE_URL` **must end with `_test`** or `tests/conftest.py` aborts. The test fixtures
drop and recreate every table, so never point it at a real database.

---

## 2. Layout

```text
app/
├─ main.py                 FastAPI app, CORS, router registration, /api/health, /uploads mount
├─ auth/                   login, JWT, password hashing, role dependencies
├─ users/                  staff CRUD (owner only)
├─ inventory/              products + categories
├─ purchases/              restocking
├─ sales/                  POS checkout + receipts
├─ returns/                customer returns
├─ expenses/               expense log (owner only)
├─ importer/               CSV/XLSX preview + replace (haris only)
├─ costing/engine.py       weighted-average cost
├─ transactions/stock_manager.py   the only stock writer
├─ core/                   config.py, database.py, file_storage.py
└─ models/                 SQLAlchemy tables + role constants
migrations/                Alembic env + versions
tests/                     conftest.py, factories.py, test_*.py
DECISIONS.md               agreed cross-team rules (read it)
```

Every domain package follows the same four-file pattern:

| File | Responsibility |
| --- | --- |
| `router.py` | HTTP shape, dependencies/roles, maps domain errors to `HTTPException`. |
| `service.py` | Business logic + the single `await db.commit()`. |
| `schemas.py` | Pydantic request/response models. |
| Model | In `app/models/<name>.py`, exported through `app/models/__init__.py`. |

**Dependency direction:** router → service → models/costing/stock_manager. Services never import
routers. Cross-cutting helpers live in `app/core/`, `app/auth/`, `app/costing/`,
`app/transactions/`.

---

## 3. Request lifecycle and transactions (critical)

```text
request
  → router (auth dependency + role check + Pydantic validation)
  → service (load rows, enforce rules, adjust stock, calculate totals)
  → await db.commit()  ← exactly once, at the end of the service
  → response_model serialization
```

`app/core/database.py`:

- `get_db` yields one `AsyncSession` per request and **never commits**.
- On an exception the session closes and the whole request rolls back.
- Routes should use the `DbSession` annotated alias (`async def route(db: DbSession)`).

Rules that follow from this:

1. Do not call `db.commit()` in a router, helper, or loop. Only the top-level service function
   that completes the operation commits.
2. Use `await db.flush()` to get generated ids or to push changes before later queries.
3. Multi-step operations (sale, return, purchase) must be all-or-nothing.
4. If you add a new service, mirror the existing style: do the work, commit once, return ORM
   objects or plain dicts.

---

## 4. Auth, roles, and endpoint access

- JWT is HS256, 8-hour expiry (`ACCESS_TOKEN_EXPIRE_MINUTES`), payload `sub` + `role`.
- `get_current_user` re-reads the user from the database, so deactivation and role changes take
  effect immediately even with an old token.
- `require_role("owner", "stock_keeper")` returns a dependency; the route gets the `User`.
- Invalid token → `401`; wrong role → `403`; inactive user → `401`.
- Passwords are bcrypt via passlib, hashed in a worker thread.
- `DELETE /api/auth/account` deactivates and anonymizes while keeping history.

Roles: `owner`, `cashier`, `stock_keeper` (constants in `app/models/user.py`).

| Area | Endpoint | Who |
| --- | --- | --- |
| Health | `GET /api/health` | public |
| Auth | `POST /api/auth/login` | public |
| Auth | `GET /api/auth/me`, `POST /api/auth/logout`, `DELETE /api/auth/account` | any authenticated user |
| Users | `GET/POST /api/users`, `PATCH /api/users/{id}` | owner |
| Categories | `GET /api/categories` | any authenticated user |
| Categories | `POST /api/categories` | owner, stock_keeper |
| Products | `GET /api/products`, `GET /api/products/low-stock`, `GET /api/products/{id}` | any authenticated user (cashier gets the restricted view) |
| Products | `POST /api/products`, `PATCH/DELETE /api/products/{id}`, `POST /api/products/{id}/image` | owner, stock_keeper |
| Purchases | `GET/POST /api/purchases` | owner, stock_keeper |
| Sales | `POST /api/sales` | cashier, owner |
| Sales | `GET /api/sales` | owner |
| Sales | `GET /api/sales/{id}` | cashier, owner |
| Returns | `GET/POST /api/returns` | cashier, owner |
| Expenses | `GET/POST /api/expenses`, `PATCH/DELETE /api/expenses/{id}` | owner |
| Import (haris only) | `POST /api/import/preview`, `POST /api/import/database` | owner |

**Cashier product view:** `_shape()` in `app/inventory/router.py` returns `ProductSaleView`
(no `cost_price`, no `min_threshold`) unless the role is owner or stock_keeper. Preserve that
fail-safe: never serialize cost data to a cashier.

**Self-protection:** `PATCH /api/users/{id}` refuses to change your own role or deactivate your
own account (`SelfChangeError`).

---

## 5. Business invariants

These are the rules that keep the data correct. Breaking one silently corrupts stock or profit.

### Stock — `app/transactions/stock_manager.py`

- The **only** place that writes `Product.stock_quantity`.
- `adjust_stock` locks the row (`SELECT ... FOR UPDATE`), applies the delta, checks for negative
  stock, and `flush()`es. It **never commits**.
- Callers touching several products must lock in **increasing product_id order** to avoid
  deadlocks (`DECISIONS.md` item 3).
- Raises `InsufficientStockError` / `ProductNotFoundError` for routers to map to 400/404.
- Reasons: `purchase`, `sale`, `return`, `adjustment`.

### Costing — `app/costing/engine.py`

- `Product.cost_price` is the **weighted-average cost**, recalculated on every purchase.
- Sales snapshot `unit_cost` at sale time so historical profit never changes.
- `unit_price` is also snapshotted; receipts never re-read the live price.

### Sales

- `SaleCreate` has `items[]` (`product_id`, `quantity > 0`), `payment_method`, optional
  `customer_name`.
- Prices and costs are copied onto `SaleItem`; `total_amount` is the sum of subtotals.
- The cashier comes from the token, never from the body.
- Response is `SaleReceipt` with `cashier_name`, item snapshots, and totals.

### Returns

- Returns reference an existing `sale_id` and restock the returned quantities through
  `stock_manager`.
- Returns do not modify the original sale; they are their own record (`returns`,
  `return_items`).
- Validate that the returned quantity does not exceed what was sold (see
  `app/returns/service.py`).

### Products

- Soft delete only: `DELETE /api/products/{id}` sets `is_active = False`. Never hard-delete.
- Low stock = active products with `stock_quantity <= min_threshold`.
- `category` is joined eagerly for serialization.
- Uploads: `POST /api/products/{id}/image` accepts PNG/JPEG/WebP up to 5 MB, detects type from
  bytes (not the filename), writes `uploads/products/{id}.{ext}`, replaces an older extension,
  and stores `image_path`. Files are served from `/uploads/...`, not under `/api`.

### Purchases

- Quantity is a whole number 1..`MAX_QUANTITY`; `unit_cost >= 0`.
- Records supplier/note/creator, increases stock, and updates weighted-average cost atomically.

### Expenses

- Categories are free-form strings; amounts are floats; owner-only.

### Importer (haris only)

- Owner-only, max 10 MB, CSV or XLSX.
- `preview` parses and validates without writing; `database` **replaces** the catalog.
- Treat it as destructive: require explicit intent and confirm the file shape in tests.

### Users and auth

- Usernames are unique; `UserCreate` requires a 3–50 char username with no spaces and an 8–72
  char password (`app/users/schemas.py`).
- Deactivation keeps transaction history intact.

---

## 6. Models and schemas

Tables (`app/models/`): `users`, `categories`, `products`, `purchases`, `sales`, `sale_items`,
`returns`, `return_items`, `expenses`.

Conventions:

- SQLAlchemy 2 typed mappings: `Mapped[...]` + `mapped_column(...)`.
- Every table inherits `app.models.base.Base`.
- Database-level `CheckConstraint`s back up business rules (non-negative stock/cost/prices,
  positive quantities, valid roles).
- Foreign keys are real FKs; relationships use `lazy="joined"` or `lazy="selectin"`
  deliberately.
- Import every new model in `app/models/__init__.py` so Alembic autogenerate sees it.
- Pydantic v2 models live in each package's `schemas.py`; use `ConfigDict(from_attributes=True)`
  when returning ORM objects, and `Field(...)` for validation limits.
- Response money stays `float` (current contract). Do not switch to `Decimal` without updating
  the frontend and twin backend.
- Error details are short strings (`"Product not found"`, `"Insufficient stock..."`); the
  frontend surfaces `error.response.data.detail`.

---

## 7. Migrations and the twin backend

Both `haris-sales-operations-backend` and `yousuf-catalog-procurement` share the same schema and
the same Alembic revision chain (`8750843428d5_initial_tables`,
`a1c3e5f7b9d2_add_sale_item_unit_cost`). They point at the same `shopscope` database.

When you change a model:

1. Create the migration in the backend you are editing:
   `uv run alembic revision --autogenerate -m "describe change"`.
2. Inspect the generated file. Autogenerate misses check constraints, server defaults, index
   names, and data backfills — fix them by hand.
3. Add the **same revision file and model change** to the twin backend so both agree on the
   database. Never create two different revisions for the same table change.
4. Run `uv run alembic upgrade head` from each project.
5. If you add a data backfill, make it idempotent and runnable on an existing database.

Rules:

- Never edit an applied migration; add a new one.
- Never `drop_all` a real database to "fix" drift.
- Imports at the top of migration files are fine, but `migrations/env.py` already imports
  `app.models`, so all models must be exported there.

---

## 8. Tests

`tests/conftest.py` provides:

| Fixture | What it is |
| --- | --- |
| `engine` | Session-scoped engine on `TEST_DATABASE_URL`; drops/creates all tables. |
| `db` | Per-test `AsyncSession` inside an outer transaction, rolled back afterwards. |
| `client` | `httpx.AsyncClient` over `ASGITransport(app)`; `get_db` is overridden to use `db`. |

So route tests use the same session as the test body: create rows with `db`, then call the API.
`tests/factories.py` has `create_user`, `create_category`, `create_product`, `auth_header`.

Pattern:

```python
async def test_something(client, db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=10)
    user = await create_user(db, role="cashier")
    response = await client.post("/api/sales", json={...}, headers=auth_header(user))
    assert response.status_code == 201
```

Pytest config: `asyncio_mode = "auto"`, session-scoped loops, `testpaths = ["tests"]`.
Add tests next to the behavior you change — especially stock, totals, role access, and error
codes. Database state leaks are a sign you committed inside a helper.

Useful checks:

- Assert the response body shape the frontend consumes.
- Assert stock before/after for sale/return/purchase.
- Assert cashier cannot read cost fields.
- Assert 400/403/404 paths, not just the happy path.

---

## 9. Deployment

- `haris-.../api/index.py` re-exports `app` for Vercel; `vercel.json` rewrites all paths to it.
- `yousuf-...` has no Vercel entry point; run it as a normal ASGI service.
- Production uses the same env vars; keep `JWT_SECRET` and database URLs in the platform's
  secret store, never in the repo.
- `uploads/` is local disk. On ephemeral/serverless hosts, product images disappear unless the
  directory is a mounted volume or object storage. Say so if a task touches images.
- CORS origins come from `CORS_ORIGINS`; add the deployed frontend origin there.

---

## 10. Recipes

### Add an endpoint

1. Add request/response models to the package's `schemas.py`.
2. Add the service function. Load rows, enforce rules, mutate, then `await db.commit()` once.
3. Add the route with the correct `require_role(...)` dependency and `response_model`.
4. Map domain exceptions to `HTTPException` with a clear `detail`.
5. Add a test covering success, auth failure, and the main business error.
6. Run `uv run pytest -v` and `uv run ruff check app tests`.

### Add a table or column

1. Add/modify the SQLAlchemy model with typed mappings and constraints.
2. Export it in `app/models/__init__.py`.
3. Autogenerate a migration, inspect and repair it.
4. Mirror the model + migration in the twin backend.
5. Update schemas, services, routers, and tests.
6. Run migrations and the full suite in both projects.

### Add a stock-changing operation

1. Do **not** write `stock_quantity` directly.
2. Call `adjust_stock(db, product_id, delta, reason)` for each product, in ascending id order.
3. Do other work (totals, rows) in the same service.
4. Commit once at the end.
5. Test insufficient stock, unknown product, and concurrent-order behavior.

### Add a role-restricted route

```python
from app.auth.dependencies import require_role

OwnerUser = Annotated[User, Depends(require_role("owner"))]

@router.post("", response_model=ThingOut, status_code=201)
async def create_thing(body: ThingCreate, _: OwnerUser, db: DbSession):
    return await service.create_thing(db, body)
```

### Add an upload handler

Reuse `app/core/file_storage.py` (`save_upload_file`) rather than writing bytes yourself. It
enforces 5 MB, sniffs the real file type, sanitizes the filename, and replaces old extensions.

---

## 11. Known traps

1. **Running from the repo root** — `.env` is resolved relative to the cwd, so `settings` fails
   or reads the wrong database. Always `cd` into the project.
2. **Committing twice / committing in a helper** — breaks atomic sales and returns.
3. **Writing stock directly** — bypasses row locks and the non-negative check.
4. **Locking products out of id order** — can deadlock two concurrent checkouts.
5. **Forgetting `app/models/__init__.py`** — Alembic autogenerate silently misses the table.
6. **Editing an old migration** — deployed databases will not re-run it; add a new revision.
7. **Changing only one twin backend** — the shared database then disagrees with the other
   service's models.
8. **Leaking cost fields to cashiers** — `ProductSaleView` exists for a reason.
9. **Hard-deleting products** — history and FKs depend on them; use `is_active`.
10. **Ignoring check constraints in autogenerate** — always review the generated migration.
11. **Using the real `DATABASE_URL` in tests** — `conftest.py` wipes tables.
12. **Returning ORM objects without `from_attributes`** — Pydantic v2 will reject them.
13. **Changing response shapes alone** — the frontend TypeScript types and
    `arslan-frontend/src/lib/mock-data.ts` must match.
14. **Serving uploads from `/api`** — they live at `/uploads/...` on the API origin.

---

## 12. Before you finish (backend checklist)

- [ ] `uv run pytest -v` passes.
- [ ] `uv run ruff check app tests` is clean.
- [ ] The migration runs from an empty database and from the current head.
- [ ] Model + migration are mirrored in the twin backend when the schema changed.
- [ ] Stock changes go through `stock_manager`; the service commits exactly once.
- [ ] Role checks match the access table in §4.
- [ ] Response/request shapes still match the frontend types and mock data.
- [ ] No `.env`, `.venv/`, `__pycache__/`, uploads, or database files are staged.
