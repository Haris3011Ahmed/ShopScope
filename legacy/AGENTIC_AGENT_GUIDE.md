# AGENTIC_AGENT_GUIDE.md — AI service

Practical guide for coding agents working in **`arslan-agentic-backend/`**.

This is a small, single-purpose FastAPI service that fronts Gemini for chat and business
projections. Read this whole file before editing. Repository-wide rules are in
[`AGENTS.md`](AGENTS.md).

---

## 0. The short version

- **Stack:** Python 3.12+, FastAPI, Uvicorn, Pydantic v2, `google-genai` (Gemini), httpx.
- **No database.** It reads store data through the operational API (or a frontend-supplied
  snapshot) and **never writes**.
- **Run:** `python -m venv .venv`, install `requirements.txt`, copy `.env.example` to `.env`, set
  `GEMINI_API_KEY`, then `uvicorn app.main:app --port 8010`.
- **Endpoints:** `GET /health`, `POST /api/ai/chat`,
  `POST /api/ai/projections/{topic_id}`, plus an `/api/*` proxy.
- **The gate:** `python -m pytest` must pass. Do not call Gemini in tests.
- **Contract:** response shapes must match `arslan-frontend/src/features/ai/` exactly.

---

## 1. Commands

Run from `arslan-agentic-backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env      # then set GEMINI_API_KEY

.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
.\.venv\Scripts\python.exe -m pytest
```

This project uses plain `venv` + `requirements.txt`, **not** `uv`. Do not convert it.

`.env` keys (`app/settings.py`):

```dotenv
GEMINI_API_KEY=...                 # required for live calls
GEMINI_MODEL=gemini-3.5-flash-lite
SHOPSCOPES_API_URL=http://localhost:8000/api
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
PORT=8010
```

`settings.py` resolves `.env` from the project root via `Path(__file__)`, so commands do not
depend on the current working directory. Restart the server after changing `.env`.

---

## 2. Layout

```text
app/
├─ main.py        FastAPI app, request/response models, endpoints, Gemini loop, proxy
├─ data.py        StoreData — read-only adapter: snapshot or live operational API
└─ settings.py    pydantic-settings configuration
tests/
└─ test_api.py    endpoint validation + snapshot aggregation tests (no Gemini calls)
api/index.py      Vercel entry point (`from app.main import app`)
vercel.json       rewrites everything to /api/index
```

Everything is intentionally in `main.py` and `data.py`. Keep it that way unless a change is
genuinely large; adding layers makes this service harder to follow than the code it replaces.

**Read order when debugging:** `main.py` routes → `run_tool` → `data.py` method → Gemini call
config.

---

## 3. Request flow

### Chat

```text
POST /api/ai/chat
  → validate ChatRequest (message 1..6000 chars)
  → get_client()            (503 if GEMINI_API_KEY is missing)
  → get_store()             (snapshot from body, else live SHOPSCOPES_API_URL + Authorization)
  → keep last MAX_HISTORY_MESSAGES (20) history messages
  → Gemini with the 5 read-only tool declarations, temperature 0.3
  → loop up to 4 model turns:
       no function calls → return { reply, tool_calls }
       function calls    → run them concurrently, append chips + function responses
  → more than 4 rounds → 502
```

- The response is `{ "reply": str, "tool_calls": [{ "name", "label", "resultSummary" }] }`.
- `tool_calls` are UI chips describing data reads, not actions the AI performed.
- Any generation failure becomes `502` with a generic detail; `HTTPException`s (503/422/404)
  pass through.
- History roles are `"user"` / `"assistant"`; each text is capped at 6000 chars.
- The system prompt states: read data before answering, never invent data, answer in PKR, be
  concise, never claim to change anything.

### Projections

```text
POST /api/ai/projections/{topic_id}
  → 404 if topic_id not in TOPICS (before touching Gemini)
  → run all 5 data tools
  → one Gemini call with response_mime_type="application/json"
    and response_json_schema=Projection.model_json_schema()
  → validate JSON into Projection, force result.topic = topic_id
  → return Projection
```

Projection schema:

```text
topic, summary, strengths[], weaknesses[], points_of_concern[],
opportunities[], actions[{ action, rationale, confidence_score (0..1), estimated_impact }]
```

### Proxy

`/api/{path:path}` forwards every other method to `SHOPSCOPES_API_URL` so the frontend can keep a
single API root. It is a **transparent read/write proxy** for the operational API, not part of
the AI logic.

---

## 4. Endpoints

| Method | Path | Purpose | Errors |
| --- | --- | --- | --- |
| `GET` | `/health` | `{ status, model, gemini_configured, store_data_configured }` | — |
| `POST` | `/api/ai/chat` | Chat with tool-grounded store data. | 422 bad body, 503 no key, 502 provider failure |
| `POST` | `/api/ai/projections/{topic_id}` | Structured business projection. | 404 unknown topic, 422 bad body, 503 no key, 502 provider failure |
| `*` | `/api/{path}` | Proxy to the operational API. | 503 if `SHOPSCOPES_API_URL` is unset, 502 if upstream fails |

Note: health is `/health`, **not** `/api/health`. The operational backend uses `/api/health`;
this service does not.

CORS: `allow_origins` comes from `CORS_ORIGINS`, methods are `GET, POST, OPTIONS`, headers are
`Authorization, Content-Type`. The proxy accepts other methods server-side, but browser preflight
for `PATCH`/`DELETE` through the proxy will fail unless CORS methods are widened. The frontend
should normally call the operational API directly for those.

---

## 5. Gemini tools

Declared in `TOOLS` in `main.py`; executed by `run_tool` → `StoreData`:

| Tool | StoreData method | Returns |
| --- | --- | --- |
| `get_low_stock_items` | `low_stock` | `{ count, items[{name, stock, threshold}], truncated }` (max 25 items) |
| `get_inventory_value` | `inventory_value` | `{ currency: "PKR", sell_value, product_count }` |
| `get_sales_summary` | `sales_summary` | `{ sale_count, revenue, revenue_by_category[[name, value]], top_products[[name, value]] }` |
| `get_expense_summary` | `expense_summary` | `{ entry_count, total, by_category{...} }` |
| `get_purchase_summary` | `purchase_summary` | `{ purchase_count, purchases[last 50] }` |

Rules:

- Tools are **read-only**. Never add a tool that mutates store data.
- Chat executes calls from one Gemini turn concurrently (`asyncio.gather`). Keep tools
  independent.
- Projection runs the five tools sequentially; keep them fast and tolerant of missing data.
- A tool failure returns `{ "error": "..." }` to Gemini instead of raising, so the model can say
  data is unavailable.
- When adding a tool, update **all** of: `TOOLS`, `run_tool`'s function map, `StoreData`, the chip
  label map, and the projection context list. Missing one is the usual bug.

Model-facing tool parameters use Google's schema style (`{"type": "OBJECT", "properties": {}}`),
not Pydantic-generated JSON Schema.

---

## 6. Store data adapter

`app/data.py` has two modes, selected per request:

1. **Snapshot mode** — `store_context` is present in the request body (the frontend sends its
   in-browser mock data). All aggregation happens locally over `products`, `categories`, `sales`,
   `expenses`, and `purchases`. No network calls.
2. **Live mode** — no snapshot; `StoreData._get` calls `SHOPSCOPES_API_URL` with the caller's
   `Authorization: Bearer` token. Allowed reads: `/products`, `/products/low-stock`,
   `/categories`, `/sales`, `/expenses`, `/purchases`.

Details that matter:

- Inactive products (`is_active: false`) are excluded from low-stock and inventory value.
- Money is cast with `float(...)` because snapshot values may be strings.
- `low_stock` truncates items to 25 and sets `truncated`.
- `purchase_summary` returns the last 50 purchases.
- With no `api_url` and no snapshot, `_get` raises `RuntimeError`; `run_tool` converts that into
  an error payload for the model.
- The agentic service does not verify tokens. The operational API does, so an expired/invalid
  token simply yields an upstream error payload.

---

## 7. Projection topics

Defined once in `main.py` (`TOPICS`), mirrored by
`arslan-frontend/src/features/ai/projectionTopics.ts` and the mock insights in
`arslan-frontend/src/lib/mock-data.ts`:

```text
growth-opportunities           risk-assessment
cash-flow-health               inventory-health
pricing-strategy               expansion-readiness
seasonal-demand-forecasting    supplier-reorder-optimization
customer-basket-cross-sell
```

Adding one requires all three places. The frontend IDs are the contract; do not rename existing
IDs.

---

## 8. Tests

`tests/test_api.py` uses `fastapi.testclient.TestClient` and `pytest-asyncio`:

- Health returns 200 with `gemini_configured`.
- Empty chat message returns 422 **before** any provider call.
- Unknown projection topic returns 404 **before** any provider call.
- `StoreData` snapshot aggregation is tested directly (low stock excludes inactive, inventory
  value uses active products and handles string prices).

Keep tests provider-free and deterministic: pass `store_context` snapshots or call `StoreData`
methods directly. Mock Gemini only if you must test the loop; never require a real key in CI.

---

## 9. Deployment

- `api/index.py` re-exports `app`; `vercel.json` rewrites all paths to it.
- Set `GEMINI_API_KEY`, `GEMINI_MODEL`, `SHOPSCOPES_API_URL`, and `CORS_ORIGINS` in the hosting
  environment. Never commit the key.
- The frontend's `VITE_AGENTIC_API_URL` points at this service's `/api` root.
- The proxy means this service can be the single API root when `SHOPSCOPES_API_URL` is set;
  otherwise only the AI routes work.

---

## 10. Recipes

### Add a read-only tool

1. Add the declaration to `TOOLS` with a clear description and empty `OBJECT` parameters.
2. Add the method to `StoreData`, supporting **both** snapshot and live mode.
3. Register it in `run_tool`'s `funcs` map.
4. Add a human label to the chip label map.
5. Add it to the projection context gathering list.
6. Add a snapshot test for the aggregation logic.
7. `python -m pytest`.

### Add a projection topic

1. Add `"id": "Label"` to `TOPICS`.
2. Add the same id/label/icon/description to the frontend `projectionTopics.ts`.
3. Add a mock insight branch in the frontend `mock-data.ts` so guest mode works.
4. `python -m pytest`.

### Change the prompt or model

- Model: `GEMINI_MODEL` in `.env` / `settings.py`; keep the default in sync with the README.
- Prompt: edit the relevant `system_instruction` or projection prompt. Keep the constraints
  (read data first, no invented data, PKR, read-only).
- Keep `temperature` low (currently 0.3) and the 4-round cap.

### Add an endpoint

- Put it **above** the catch-all `/api/{path:path}` proxy; Starlette matches routes in
  declaration order.
- Use a Pydantic request model with explicit length limits.
- Map missing configuration to `503`, provider failures to `502`, bad input to `422`/`400`.
- Never expose the API key, raw upstream bodies, or stack traces in responses.

### Update response shapes

Coordinate with the frontend (`features/ai/api.ts`, `chat-api.ts`, `projectionTopics.ts`) and
the mock layer. The frontend renders `Projection` and chat chips directly.

---

## 11. Known traps

1. **Route order vs. the proxy.** Anything added after `/api/{path:path}` is unreachable. Keep
   specific routes above it.
2. **Health path confusion.** This service is `/health`; the operational backend is
   `/api/health`.
3. **Frontend mock mode hides this service.** When the auth token is `mock-token`, the frontend
   answers `/ai/*` from `mock-data.ts` and never calls this backend. Log in against the real
   backend to test live Gemini.
4. **Snapshot wins.** If `store_context` is present, `SHOPSCOPES_API_URL` is ignored. Stale
   snapshots produce stale answers.
5. **No writes, ever.** The AI must not create sales, adjust stock, or change prices.
6. **Tool registration is five places.** Missing the chip label or projection list causes
   misleading UI or missing context.
7. **Four-round cap.** Complex questions may hit it; the result is a controlled 502, not a hang.
8. **History truncation.** Only the last 20 messages are sent; do not assume full conversation
   memory.
9. **Tests must not call Gemini.** Use snapshots or `StoreData` directly; CI has no key.
10. **JSON schema limitations.** Projection output uses Pydantic's schema; keep models simple and
    avoid exotic validators/types that Gemini's structured output may reject.
11. **Proxy header handling.** Hop-by-hop and encoding headers are stripped intentionally; do
    not re-add `content-encoding`/`content-length`.
12. **CORS methods are narrower than the proxy.** Browser `PATCH`/`DELETE` through this service
    needs `CORS_ORIGINS` + `allow_methods` updated, or should go to the operational API directly.
13. **The key is server-side only.** Never move `GEMINI_API_KEY` into a `VITE_*` variable or
    expose it to the client.

---

## 12. Before you finish (agentic checklist)

- [ ] `python -m pytest` passes without a live Gemini key.
- [ ] Chat still returns `{ reply, tool_calls }` with the expected chip fields.
- [ ] Projection still returns the exact `Projection` shape, with `topic` set to the request id.
- [ ] New tools/topics are registered everywhere they are needed.
- [ ] The service remains read-only.
- [ ] Errors are 404/422/502/503 with no secrets or stack traces.
- [ ] Frontend types + mock data match any shape change.
- [ ] No `.env`, `.venv/`, or `__pycache__/` files are staged.
