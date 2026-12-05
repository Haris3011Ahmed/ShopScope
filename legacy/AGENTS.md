# AGENTS.md — ShopScope

Operating guide for coding agents working in this repository.

Read this file first, then the focused guide for the area you are editing:

- [`FRONTEND_AGENT_GUIDE.md`](FRONTEND_AGENT_GUIDE.md) — the React web app.
- [`BACKEND_AGENT_GUIDE.md`](BACKEND_AGENT_GUIDE.md) — the operational FastAPI services.
- [`AGENTIC_AGENT_GUIDE.md`](AGENTIC_AGENT_GUIDE.md) — the Gemini AI service.

---

## 1. Golden rules

1. **Never change an API contract silently.** The frontend, the three backends, and the mock
   data layer share request/response shapes. If a shape must change, update every affected side
   and say so in the PR/commit description.
2. **Each project has its own dependencies and `.env`.** Keep virtualenvs and environment files
   separate per project so commands resolve correctly.
3. **Never commit secrets or generated files:** `.env`, `.venv/`, `node_modules/`, `dist/`,
   `__pycache__/`, `*.tsbuildinfo`, uploads, databases, logs.
4. **Make the smallest diff that solves the task.** Match surrounding naming, formatting, and
   patterns. Do not upgrade dependencies, reformat whole files, or delete unrelated code.
5. **Verify what you touched** with the commands in section 6. Type check the frontend, test the
   backend you changed.
6. **Investigate existing files before overwriting.** Unfamiliar files or uncommitted changes
   may contain work in progress.

---

## 2. Documentation map

| File | Use it for |
| --- | --- |
| [`README.md`](README.md) | Product overview, repository map, architecture summary. |
| [`SETUP.md`](SETUP.md) | Full local setup: PostgreSQL, Python envs, migrations, `start:all`, troubleshooting. |
| [`COLLABORATION.md`](COLLABORATION.md) | Workstreams and how the pieces fit together. |
| [`FRONTEND_AGENT_GUIDE.md`](FRONTEND_AGENT_GUIDE.md) | **Required** before frontend work: routes, data layer, UI kit, styling, recipes. |
| [`BACKEND_AGENT_GUIDE.md`](BACKEND_AGENT_GUIDE.md) | **Required** before operational backend work: transactions, roles, models, migrations, tests. |
| [`AGENTIC_AGENT_GUIDE.md`](AGENTIC_AGENT_GUIDE.md) | **Required** before AI service work: endpoints, Gemini tools, snapshots, projection contract. |
| `arslan-agentic-backend/README.md` | AI service setup, endpoints, Gemini configuration. |
| `haris-sales-operations-backend/README.md` | Sales backend setup, commands, schema rules. |
| `yousuf-catalog-procurement/README.md` | Catalog/procurement backend setup, commands, schema rules. |

When a local README and this file disagree, the local README wins for that project. Report the
drift instead of guessing.

---

## 3. Repository map

| Path | What it is | Key entry points |
| --- | --- | --- |
| `arslan-frontend/` | React + Vite web application. | `src/main.tsx`, `src/app/router.tsx`, `src/features/` |
| `arslan-agentic-backend/` | FastAPI AI service: chat + projections via Gemini. | `app/main.py`, `app/data.py`, `app/settings.py` |
| `haris-sales-operations-backend/` | FastAPI + PostgreSQL sales operations service and shared data foundation. | `app/main.py`, `app/*/router.py`, `app/models/` |
| `yousuf-catalog-procurement/` | FastAPI + PostgreSQL catalog/procurement service; same data model as the sales backend, without the importer. | `app/main.py`, `app/*/router.py`, `app/models/` |
| `stock_manager.py` (root) | Standalone stock-management helper kept at the root. | — |
| `.github/workflows/` | CI for frontend and the three backends. | `frontend-ci.yml`, `*-backend-ci.yml` |
| Root `*.md`, `.gitignore` | Repository documentation and hygiene. | — |

**Layering:** the frontend calls the operational API (sales/catalog/inventory/etc.) and the AI
service. The AI service may read operational data, but never writes store data. The operational
backends provide persistence; the frontend handles presentation and client-side state.

---

## 4. Tech stack

### Frontend (`arslan-frontend/`)

- React 18 + TypeScript 5 (strict), Vite 5
- React Router 6, Zustand 4 (with `persist`), `lucide-react` icons
- Plain CSS with design tokens; **no Tailwind, no component library, no test runner**
- `@` path alias → `arslan-frontend/src`
- Build/type check: `npm run build` (`tsc -b && vite build`)

### Operational backends (`haris-...`, `yousuf-...`)

- Python 3.12+, FastAPI, SQLAlchemy 2 async, asyncpg, Alembic
- PostgreSQL (`shopscope` for app, `shopscope_test` for tests)
- Pydantic v2 / pydantic-settings, JWT auth (passlib/bcrypt)
- `uv` for dependency and command management; Ruff for linting
- Pytest + pytest-asyncio + httpx for tests

### Agentic backend (`arslan-agentic-backend/`)

- Python 3.12+, FastAPI, Uvicorn
- `google-genai` (Gemini), Pydantic, httpx
- Plain `venv` + `requirements.txt` (not `uv`); Pytest for tests

### Shared conventions

- Backend routes are `/api/...`; the frontend treats `VITE_API_URL` as the `/api` root.
- AI routes are sent to `VITE_AGENTIC_API_URL` because the frontend detects paths starting
  with `/ai/`.
- Money is `float` in the current backend spec.
- Auth uses bearer tokens; roles are `owner`, `cashier`, and `stock_keeper`.

---

## 5. How the system runs

| Service | Directory | Local URL | Started by |
| --- | --- | --- | --- |
| Web app | `arslan-frontend/` | http://localhost:5173 | `npm run dev` |
| Sales operations API | `haris-sales-operations-backend/` | http://localhost:8000 | `npm run backend` or `uv run fastapi dev app/main.py` |
| Agentic API | `arslan-agentic-backend/` | http://localhost:8010 | `npm run agentic` |
| Catalog API | `yousuf-catalog-procurement/` | project-defined (not in `start:all`) | Run separately |

From `arslan-frontend/`, `npm run start:all` launches web + sales API + agentic API together.
It expects each backend `.venv` to exist. The catalog backend is deliberately not part of it.

Data flow:

```text
Browser
  ├─ /api/*      → haris-sales-operations-backend (sales, inventory, expenses, users, ...)
  └─ /api/ai/*   → arslan-agentic-backend (chat, projections) → Gemini

arslan-frontend ─ mock mode (guest token) → in-browser demo data, no server needed
```

In guest/mock mode, the frontend serves all non-AI requests from `src/lib/mock-data.ts`. The AI
service can receive the current demo snapshot with AI requests; it never writes store data.

---

## 6. Command cheat sheet

Run commands **from the project directory**, not the repo root (there is no root package).

### Frontend

```bash
cd arslan-frontend
npm install
npm run dev          # Vite dev server on :5173
npm run build        # type check + production build (CI runs this)
npm run preview      # preview the production build
```

### Sales operations backend

```bash
cd haris-sales-operations-backend
Copy-Item .env.example .env   # first time; edit database credentials
uv sync --all-groups
uv run alembic upgrade head
uv run fastapi dev app/main.py
uv run pytest -v
uv run ruff check app tests
```

### Catalog/procurement backend

```bash
cd yousuf-catalog-procurement
Copy-Item .env.example .env   # first time; edit database credentials
uv sync --all-groups
uv run alembic upgrade head
uv run fastapi dev app/main.py
uv run pytest -v
uv run ruff check app tests
```

### Agentic backend

```bash
cd arslan-agentic-backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
python -m pytest
```

`SETUP.md` has the full Windows walkthrough and troubleshooting list.

---

## 7. Cross-project contracts

### Operational API

The operational backends expose the same core contract under `/api`:

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`, `DELETE /auth/account` |
| Users | `GET/POST /users`, `PATCH /users/{id}` |
| Categories | `GET/POST /categories` |
| Products | `GET/POST /products`, `GET /products/low-stock`, `GET/PATCH/DELETE /products/{id}`, `POST /products/{id}/image` |
| Purchases | `GET/POST /purchases` |
| Sales | `GET/POST /sales`, `GET /sales/{id}` |
| Returns | `GET/POST /returns` |
| Expenses | `GET/POST /expenses`, `PATCH/DELETE /expenses/{id}` |
| Import (sales backend only) | `POST /import/preview`, `POST /import/database` |

The precise TypeScript shapes live in `arslan-frontend/src/features/*/api.ts`; the mock
implementation in `arslan-frontend/src/lib/mock-data.ts` is the executable contract for frontend
work. If you add an endpoint, update both sides plus the mock.

### AI API

| Endpoint | Request | Response |
| --- | --- | --- |
| `POST /api/ai/chat` | `{ message, history, store_context? }` | `{ reply, tool_calls[] }` |
| `POST /api/ai/projections/{topic_id}` | `{}` | `ProjectionInsight` |
| `GET /health` | — | Service/model status, no credentials |

Supported projection topic IDs are defined in
`arslan-frontend/src/features/ai/projectionTopics.ts` (9 topics). Keep frontend and backend in
sync when adding one.

### Shared database caveat

`haris-sales-operations-backend` and `yousuf-catalog-procurement` currently share the same data
model and Alembic history (identical migration revisions). A schema change in one usually must
be mirrored in the other so both services agree on the `shopscope` database. Never invent a
second, conflicting migration for the same tables.

---

## 8. Environment and secrets

| Project | Template | Key values |
| --- | --- | --- |
| Frontend | `arslan-frontend/.env.example` | `VITE_API_URL`, `VITE_AGENTIC_API_URL` |
| Sales backend | `haris-.../.env.example` | `DATABASE_URL`, `TEST_DATABASE_URL`, `JWT_SECRET`, `CORS_ORIGINS` |
| Catalog backend | `yousuf-.../.env.example` | same pattern as sales backend |
| Agentic backend | `arslan-agentic-backend/.env.example` | `GEMINI_API_KEY`, `GEMINI_MODEL`, `SHOPSCOPES_API_URL`, `CORS_ORIGINS`, `PORT` |

- `.env` files are ignored; only `.env.example` files are committed.
- `GEMINI_API_KEY` and JWT secrets stay server-side. Never expose them through `VITE_*`.
- Vite reads env vars at startup — restart the dev server after changing them.
- If a database password contains `@ : / # %`, URL-encode it in the connection string.

---

## 9. Working process for an agent

1. **Classify the task by area** using the repository map. If it spans projects, plan the
   contract change first.
2. **Read the local docs** for that project (`README.md`, and this file's linked guide).
3. **Locate the closest existing pattern** and extend it instead of inventing a new structure.
4. **Implement the smallest coherent change.** Keep unrelated files untouched.
5. **Verify** with the project's own command (build, tests, lint). Do not skip a failing check;
   either fix it or report it precisely.
6. **Report** what changed, which contract (if any) changed, and what you ran.

For frontend tasks, follow the recipes and traps in `FRONTEND_AGENT_GUIDE.md`.

---

## 10. Definition of done

- The change lives in the project that implements it.
- No secrets, real customer data, generated build output, or dependency folders are staged.
- API request/response changes are mirrored across frontend mocks, frontend types, and backend.
- Frontend: `npm run build` passes; the affected screen works in guest/mock mode and respects
  role visibility.
- Backend: relevant tests pass and `ruff check app tests` is clean.
- Docs are updated only if behavior, commands, or contracts actually changed.

---

## 11. Do not

- Edit `arslan-frontend/dist/` (build output) or committed `*.tsbuildinfo` files.
- Add a frontend dependency when the existing UI kit or a few lines of CSS suffice.
- Rename routes, endpoints, roles, or projection topic IDs without updating every consumer.
- Commit `.env`, `.venv`, `node_modules`, uploads, or database dumps.
- Assume root-level commands exist. They do not.
