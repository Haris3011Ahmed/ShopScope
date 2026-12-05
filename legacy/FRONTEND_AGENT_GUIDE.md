# FRONTEND_AGENT_GUIDE.md — ShopScope web app

Practical guide for coding agents working on **`arslan-frontend/`**.

Read this whole file before editing. It explains the app's architecture, where each kind of code
lives, the data/mocking contract, the UI and CSS systems, and the exact steps for common changes.
Repository-wide rules are in [`AGENTS.md`](AGENTS.md).

---

## 0. The short version

- **Stack:** React 18, TypeScript (strict), Vite 5, React Router 6, Zustand 4, `lucide-react`,
  hand-written CSS. No Tailwind, no component library, no test runner.
- **Run locally:** `cd arslan-frontend && npm install && npm run dev` → http://localhost:5173
- **The gate:** `npm run build` must pass (`tsc -b && vite build`). CI runs exactly this.
- **Focus:** the web app lives in `arslan-frontend/`; its API contract is shared with the backends.
- **Contract:** TypeScript shapes in `src/features/*/api.ts` + behaviour in
  `src/lib/mock-data.ts`. If you add a request, add its mock too.
- **Mock mode is activated by the `mock-token` auth token**, not an env var. The guest button
  and any login while no real backend is running both use it.
- **Design system:** use CSS variables and the existing primitives. Do not hardcode brand colors
  or add a UI dependency.

---

## 1. Commands

Run from `arslan-frontend/`:

| Command | Use |
| --- | --- |
| `npm install` | Install/refresh dependencies. |
| `npm run dev` | Vite dev server on port 5173 with HMR. |
| `npm run build` | Type check + production build. **Required before finishing.** |
| `npm run preview` | Serve the built app. |
| `npm run backend` | Start the sales API (expects its `.venv` and `.env`). |
| `npm run agentic` | Start the AI API on :8010 (expects its `.venv` and `.env`). |
| `npm run start:all` | Web + sales API + AI API together. |

Environment (`.env`, restart Vite after changes):

```dotenv
VITE_API_URL=http://localhost:8000/api
VITE_AGENTIC_API_URL=http://localhost:8010/api
```

There is **no `VITE_MOCK_MODE` switch in the code** (older docs mention one). Mock mode is
detected at runtime from the auth token.

---

## 2. Project layout — where to find things

```text
arslan-frontend/
├─ index.html                  Fonts, #root, favicon
├─ vite.config.ts              "@" alias → ./src
├─ tsconfig.json               Strict TS, path alias
├─ public/
│  └─ shopscope-logo.svg
├─ scripts/start-all.mjs       Starts web + sales API + AI API
└─ src/
   ├─ main.tsx                 Entry; imports every global stylesheet
   ├─ app/
   │  ├─ providers.tsx         Mounts AppearanceEffect
   │  └─ router.tsx            All routes + role guards
   ├─ components/
   │  ├─ shell/                AppShell, Sidebar
   │  ├─ ui/                   Reusable primitives (see §8)
   │  ├─ CanvasLayer.tsx       Themed background markup
   │  └─ AppearanceEffect.tsx  Writes theme attributes to <html>
   ├─ features/                One folder per product area (see §4)
   │  ├─ ai/  analytics/  appearance/  auth/  expenses/
   │  └─ importer/  inventory/  purchases/  returns/  sales/  users/
   ├─ lib/
   │  ├─ api.ts                Fetch client, base URLs, auth header, 401 handling
   │  ├─ use-api.ts            useApiGet / useApiMutation
   │  ├─ mock-data.ts          In-browser demo backend (the contract)
   │  ├─ auth-store.ts         Token + user (persisted)
   │  ├─ appearance-store.ts   Theme choices (persisted)
   │  ├─ ui-store.ts           Sidebar state (persisted)
   │  ├─ cart-store.ts         POS cart (ephemeral)
   │  ├─ appearance-options.ts Canvas/typography option lists
   │  ├─ category-color.ts     Deterministic category gradients
   │  ├─ role-color.ts         Role labels/colors
   │  ├─ errors.ts             ApiError
   │  └─ use-typewriter.ts     Chat reveal helper
   └─ styles/                  Global CSS, split by area (see §9)
```

**Rule of thumb:** a page-specific component stays in its `features/<area>/` folder. Only truly
generic, reusable UI goes in `components/ui/`. Only shared state/helpers go in `lib/`.

---

## 3. Boot, routing, and roles

Entry chain:

```text
index.html → src/main.tsx → <Providers> → <AppRouter> → <BrowserRouter> → <AppShell> → page
```

`src/main.tsx` imports every global stylesheet. `src/app/providers.tsx` mounts
`AppearanceEffect`, which writes `data-mode`, `data-canvas`, `data-type`, and `data-animations`
onto `<html>`.

### Routes and access

Defined in `src/app/router.tsx`; navigation labels in `src/components/shell/Sidebar.tsx`.
Roles: `"owner" | "cashier" | "stock_keeper"` (see `src/lib/auth-store.ts`).

| Path | Page | Allowed roles |
| --- | --- | --- |
| `/login` | `features/auth/LoginPage` | public |
| `/` | role-based redirect | authenticated |
| `/import` | `features/importer/ImportDatabasePage` | owner |
| `/pos` | `features/sales/POSPage` | cashier, owner |
| `/sales/:id` | `features/sales/ReceiptView` | cashier, owner |
| `/returns` | `features/returns/ReturnsPage` | cashier, owner |
| `/inventory` | `features/inventory/ProductListPage` | stock_keeper, owner |
| `/purchases` | `features/purchases/PurchaseFormPage` | stock_keeper, owner |
| `/expenses` | `features/expenses/ExpenseLogPage` | owner |
| `/staff` | `features/users/StaffListPage` | owner |
| `/analytics` | `features/analytics/DashboardPage` | owner |
| `/projections` | `features/ai/ProjectionsPage` | owner |
| `/ask` | `features/ai/AskShopScopePage` | owner |
| `/appearance` | `features/appearance/AppearancePage` | all authenticated |

Default redirects: cashier → `/pos`, stock_keeper → `/inventory`, everyone else → `/analytics`.

**When adding a route, update three places:** the `Route` + `RequireRole`, the `NAV_ITEMS`
entry in `Sidebar.tsx`, and (if it is a role's new home) `DefaultRedirect`.

---

## 4. Feature folder anatomy

Most features follow the same pattern. Use `features/inventory/` or `features/sales/` as the
reference.

| Feature | Pages / components | API module | Primary CSS |
| --- | --- | --- | --- |
| `auth` | `LoginPage` | `api.ts` (`useLogin`) | `auth.css` |
| `inventory` | `ProductListPage`, `ProductForm`, `LowStockWidget` | `api.ts` (`inventoryApi`) | `catalog.css` |
| `sales` | `POSPage`, `CartPanel`, `ProductCard`, `ReceiptView` | `api.ts` (`salesApi`) | `pos-fix.css`, `features.css` |
| `purchases` | `PurchaseFormPage`, `PurchaseHistoryPage`, `PurchaseImpactPreview` | `api.ts` | `purchases.css` |
| `returns` | `ReturnsPage` | `api.ts` | `features.css` |
| `expenses` | `ExpenseLogPage` | `api.ts` | `expenses-staff.css` |
| `users` | `StaffListPage`, `StaffForm` | `api.ts` | `expenses-staff.css` |
| `analytics` | `DashboardPage`, `charts.tsx` | `api.ts` (`useAnalyticsData`) | `analytics.css` |
| `ai` | `AskShopScopePage`, `ProjectionsPage`, chat/projection components | `api.ts`, `chat-api.ts` | `ai.css`, `ai-chat.css` |
| `importer` | `ImportDatabasePage` | `api.ts` | `features.css` |
| `appearance` | `AppearancePage` | — (`lib/appearance-*`) | `appearance-page.css` |

Typical page structure:

```tsx
export function SomethingPage() {
  return (
    <div className="page-curtain-wrap">
      <PageCurtain />
      <PageHeader icon={<Icon size={22} />} eyebrow="Area" title="Title" subtitle="..." action={<Button>…</Button>} />
      {/* optional StatStrip */}
      {/* toolbar, table/cards, Modal */}
    </div>
  );
}
```

Conventions used throughout:

- Named exports, function components, no default exports for pages.
- Local UI state with `useState`; server state with `useApiGet`; mutations with `useApiMutation`.
- `onDone` callbacks close modals and trigger `refetch()`.
- Loading → skeleton rows; empty → `<EmptyState>`; errors read from `error.response.data?.detail`.
- Inline `style` is used mainly for animation delays and dynamic values; layout lives in CSS.

---

## 5. Data layer

### 5.1 `src/lib/api.ts`

- `api.get/post/patch/delete` are thin wrappers over `apiFetch`.
- Non-AI paths go to `VITE_API_URL` (default `http://localhost:8000/api`).
- Paths starting with `/ai/` go to `VITE_AGENTIC_API_URL` (default `http://localhost:8010/api`).
- Adds `Authorization: Bearer <token>` from the auth store.
- JSON bodies are stringified; `isForm` sends `FormData` untouched.
- A `401` (except on `/auth/login`) clears the session and redirects to `/login`.
- A `204` returns `null`; other responses are parsed as JSON.
- Throws `ApiError` (`src/lib/errors.ts`) with `status` and `data`.

**Important:** if the token is `"mock-token"`, `apiFetch` routes *every* request — including
`/ai/*` — to `mockRequest` in `src/lib/mock-data.ts`. To exercise the real AI service you must
log in against the real backend.

### 5.2 `src/lib/use-api.ts`

```ts
const { data, loading, error, refetch } = useApiGet(() => inventoryApi.listProducts(filters), [search]);
const { mutate, isPending, error } = useApiMutation(inventoryApi.createProduct);
```

- `useApiGet` fetches on mount and whenever an entry in `deps` changes. It keeps the latest
  callback in a ref, so `deps` must contain every value that should trigger a refetch
  (filters, ids, dates). Do not pass a fresh object/array unless identity is intentional.
- `useApiMutation` returns the result or `undefined` on error, and exposes `isPending`/`error`.
  It never throws to the caller.
- React StrictMode double-invokes effects in development; duplicate GETs in dev are expected.
- There is no cache, retry, or invalidation layer. After a mutation, call `refetch()` explicitly.

### 5.3 API modules and endpoints

Each feature owns a typed `api.ts`. Reuse those functions; do not call `fetch` directly.

| Module | Calls |
| --- | --- |
| `inventory/api.ts` | `GET/POST /categories`, `GET/POST /products`, `GET /products/low-stock`, `PATCH/DELETE /products/{id}`, `POST /products/{id}/image` |
| `sales/api.ts` | `GET/POST /sales`, `GET /sales/{id}` |
| `purchases/api.ts` | `GET/POST /purchases` |
| `returns/api.ts` | `POST /returns` |
| `expenses/api.ts` | `GET/POST /expenses`, `DELETE /expenses/{id}` |
| `users/api.ts` | `GET/POST /users`, `PATCH /users/{id}` |
| `auth/api.ts` | `POST /auth/login` |
| `importer/api.ts` | `POST /import/preview`, `POST /import/database` (multipart) |
| `ai/api.ts` | `POST /ai/projections/{topicId}` |
| `ai/chat-api.ts` | `POST /ai/chat` |
| `components/shell/AppShell.tsx` | `POST /auth/logout`, `DELETE /auth/account` |

Backend source of truth: `haris-sales-operations-backend/app/**/router.py` and
`arslan-agentic-backend/app/main.py`. Match those shapes; do not invent fields.

### 5.4 Mock backend — `src/lib/mock-data.ts` (critical)

Guest mode and mock logins use an in-memory demo backend:

- Module-level arrays for products, categories, staff, purchases, sales, expenses.
- Mutations behave like the real API (stock decrements, weighted-average purchase cost, etc.).
- **State resets on page reload.** Only Zustand persisted stores survive.
- `mockRequest` matches by method + path and throws `ApiError(404, ...)` for anything not
  implemented.
- The `ProjectionInsight` and chat reply shapes are generated there.

Rules for frontend agents:

1. Every endpoint used by the UI **must** have a mock branch, or guest mode breaks.
2. Keep mock response shapes identical to the TypeScript interfaces and backend schemas.
3. Some routes are intentionally absent from the mock: `/auth/logout`, `/auth/account`, and the
   import endpoints. The shell catches logout/account failures; do not assume they work in guest
   mode.
4. Never make required UI functionality depend on real network access.

### 5.5 Auth and roles

- `useAuthStore` persists `{ token, user, isAuthenticated }` under `shopscope2-auth`.
- `useLogin` posts to `/auth/login` and calls `setSession`.
- The login page's **"Enter as guest"** button sets `mock-token` + an owner demo user.
- Any mock login (even with cashier/stock in the username) also yields `mock-token`.
- Route protection lives in `RequireRole`; sidebar filtering is separate. Keep both in sync.
- `useAuthStore.getState()` is used outside React (notably in `api.ts`).

### 5.6 Other stores

| Store | Persisted? | Purpose |
| --- | --- | --- |
| `auth-store.ts` | yes (`shopscope2-auth`) | Session/user |
| `appearance-store.ts` | yes (`shopscope2-appearance`) | Mode, canvas, brightness, typography, animations |
| `ui-store.ts` | yes (`shopscope2-ui`) | Sidebar collapsed |
| `cart-store.ts` | no | POS cart; quantity clamped to available stock |
| `ai/chat-store.ts` | no | Chat messages for the session |

---

## 6. UI kit inventory (`src/components/ui/`)

Prefer these over new markup. All class names are global CSS.

| Component | Notes |
| --- | --- |
| `Button` | `variant`: default / outline / ghost / danger / icon; `size`: sm / default / lg. `btn-glow` adds emphasis. |
| `Field`, `Input`, `Textarea`, `NativeSelect` | Label wrapper + styled controls. `NativeSelect` takes `options: { value, label }[]`. |
| `Modal` | Portal, Escape/overlay close, body scroll lock, focuses first field. |
| `Table`, `THead`, `TBody`, `TR`, `TH`, `TD` | Wrapped responsive table using `table.t`. |
| `PageHeader` | Icon, eyebrow, title, subtitle, optional action, `compact`. |
| `PageCurtain` | Per-page opening sweep; parent needs `position: relative` (`page-curtain-wrap`). |
| `StatStrip` | `items: { label, value }[]`. |
| `EmptyState` | Title, description, icon. |
| `Badge` | Variants accent / success / danger. |
| `CategoryBadge` | Deterministic gradient from category name. |
| `RoleBadge` | Role label/color. |
| `StockGauge` | Quantity vs threshold bar. |
| `CompositionBar` | Stacked segment bar (`segments: { label, value, color }[]`). |
| `StatusToggle` | Active/inactive switch with pending state. |
| `Thumb` | Gradient monogram placeholder for products. |
| `AnimatedNumber` | Digit/typewriter reveal. |
| `ThinkingLoader` | AI "thinking" indicator. |
| `SuccessBurst`, `StampBurst`, `InkStampBurst`, `WelcomeBurst` | Full-screen celebratory overlays. |
| `AppearanceEffect` (in `components/`) | Applies theme attributes to `<html>`. |
| `CanvasLayer` (in `components/`) | Themed background; used by shell and login. |

Icons come from `lucide-react`. Keep icon sizes consistent with the page you are editing
(commonly 15–22px; sidebar 18px).

---

## 7. Design language

The app deliberately has a distinctive, animated, editorial retail look. Match it:

- **Theme-driven color.** Use `var(--accent)`, `var(--accent2)`, `var(--accent3)`,
  `var(--surface-0/1/2)`, `var(--text-primary)`, `var(--text-muted)`, `var(--hairline)`,
  `var(--danger)`, `var(--success)`, `var(--warning)`, `var(--overlay)`. Never hardcode a brand
  hex. Fixed identity colors (role/category palettes) are the intentional exceptions.
- **Typography.** `var(--font-display)` for headings/numbers, `var(--font-body)` for labels and
  body. `.font-display`, `.font-mono-label`, `.tabular`, `.muted` are shared helpers.
- **Surfaces.** `.panel` for glass cards, `.btn` gradients for primary actions, `table.t` for
  data. Border radius is consistently 8–20px depending on element.
- **Motion.** Entrance animations (`soft-in`, `t-row-in-left`, `statIn`, staggered inline
  delays), shimmering gradient page titles, `PageCurtain`, cursor glows on AI/analytics pages.
  Respect the animations toggle: global CSS disables page curtains when
  `[data-animations="off"]`; new animations should degrade gracefully too.
- **Composition.** Hero header + stat strip + toolbar + table/cards is the standard page rhythm.
  Empty and loading states are first-class, not afterthoughts.
- **Copy.** Short, confident, retail-focused ("Product & Stock", "Future Projections"). Keep new
  copy in the same voice.

---

## 8. Styling system

### 8.1 Tokens and theme attributes

`src/styles/tokens.css` defines:

- Reset and base typography.
- `[data-mode="light"|"dark"]` → surfaces, text, semantic colors, overlay.
- `[data-canvas="..."]` → accent trio + glow strength. Canvases: `daybreak-grid`,
  `deep-ledger`, `aurora-drift`, `market-weave`, `current-glass`, `paper-grain`.
- `[data-type="..."]` → font pairings. Types: `grotesk-standard`, `ledger-serif`,
  `market-mono`, `signal-condensed`.
- `[data-animations="on"|"off"]` → motion opt-out.

`AppearanceEffect` sets these attributes; `appearance-store.ts` persists the choices; option
metadata lives in `lib/appearance-options.ts`. Adding a canvas/type means updating **all three**
plus the CSS block and (for canvas) the `CanvasLayer` markup/preview styles.

### 8.2 CSS file map

All CSS is imported once in `src/main.tsx`. Do not add `<style>` blocks or CSS-in-JS.

| File | Owns |
| --- | --- |
| `tokens.css` | Variables, reset, mode/canvas/type themes |
| `canvas.css` | Background canvas markup per theme |
| `components.css` | Buttons, inputs, badges, tables, modal, panel |
| `shell.css` | App shell, sidebar, topbar, content area |
| `features.css` | Shared page scaffolding, header hero, stat strip, empty state, returns/importer |
| `catalog.css` | Category badge, product list, thumbnails |
| `purchases.css` | Purchase page + crate illustration |
| `expenses-staff.css` | Expenses/staff illustrations and layouts |
| `pos-fix.css` | POS product cards and premium card shape |
| `analytics.css` | Dashboard hero/charts |
| `ai.css` / `ai-chat.css` | Projections + chat experiences and illustrations |
| `appearance-page.css` | Appearance settings page |
| `auth.css` | Login screen |
| `success-burst.css` | Celebration overlays |
| `page-curtain.css` | Page curtain sweep |

If you create a new stylesheet, add its import to `main.tsx` in the existing order. Prefer
extending the matching file over creating a new one. Global classes are not scoped — check for
name collisions with `grep` before adding a generic name.

---

## 9. Recipes

### Add a page / screen

1. Create `src/features/<area>/<Name>Page.tsx` (named export).
2. Add API types/functions in `src/features/<area>/api.ts`; add mock branches if new endpoints.
3. Add the route in `src/app/router.tsx` with the right `RequireRole`.
4. Add a `NAV_ITEMS` entry in `src/components/shell/Sidebar.tsx` with an icon and roles.
5. Update `DefaultRedirect` only if the page becomes a role's landing page.
6. Use `page-curtain-wrap` + `<PageCurtain />` + `<PageHeader>` for consistency.
7. Put new CSS in the owning stylesheet (or a new imported file).
8. Run `npm run build`.

### Add an API call

1. Add the typed function to the feature's `api.ts`.
2. Add the matching branch in `src/lib/mock-data.ts` (method + path), returning the same shape.
3. Use `useApiGet`/`useApiMutation` in the component.
4. Confirm error paths (400/404) use `ApiError` detail messages.
5. If the real backend does not support it yet, add the endpoint in the relevant backend project
   following that project's README, and keep the mock branch in sync.

### Add a form in a modal

Follow `features/inventory/ProductForm.tsx`:

- Local `useState` per field, numeric fields converted with `Number(...)` on submit.
- Validate required/empty values before mutate.
- `useApiMutation` for create/update; call `onDone()` on success so the parent closes/refetches.
- Render `Field`/`Input`/`NativeSelect` inside `<form className="stack">`.
- Show errors inline (or rely on the parent's error state).

### Add a product image / file upload

Use multipart through the API helper:

```ts
const form = new FormData();
form.append("file", file);
api.post<Product>("/products/1/image", form, true); // third arg = isForm
```

Backend returns `image_path` like `uploads/products/5.png`, served from the API host root (not
under `/api`). If you render real images, build the URL from the API origin, not
`VITE_API_URL` verbatim.

### Add an AI projection topic

1. Add the topic (id, label, description, Lucide icon) to
   `src/features/ai/projectionTopics.ts`.
2. Add a mock insight branch in `src/lib/mock-data.ts` so guest mode still works.
3. Add the new ID to the agentic backend (`arslan-agentic-backend`) as well so live generation
   supports it.
4. Keep `ProjectionInsight` fields (`topic`, `summary`, `strengths`, `weaknesses`,
   `points_of_concern`, `opportunities`, `actions[]`) unchanged unless the contract changes.

### Add a UI primitive

Only if it is genuinely reused. Put it in `components/ui/`, name the props interface, use existing
tokens, and add its CSS to `components.css`. Keep it unstyled-by-convention unless it needs a
specific visual role.

---

## 10. AI features

| Concern | Location |
| --- | --- |
| Projection topics (9 IDs) | `features/ai/projectionTopics.ts` |
| Projection request/response | `features/ai/api.ts` |
| Projection UI | `ProjectionsPage`, `ProjectionCard`, `ProjectionDetailPanel` |
| Chat request/response | `features/ai/chat-api.ts` |
| Chat state | `features/ai/chat-store.ts` (session only) |
| Chat UI | `AskShopScopePage`, `ChatMessageView`, `SuggestedPrompts`, `ToolCallChip` |
| Mock behaviour | `lib/mock-data.ts` |

Chat sends `{ message, history }` where history is the last 20 messages, and expects
`{ reply, tool_calls: [{ name, label, resultSummary }] }`. The typing/streaming effect is
client-side; there is no SSE. `store_context` is unnecessary in mock mode (mock data is local),
but the AI backend supports receiving it.

---

## 11. Known traps

1. **Mock mode is token-based.** No env var; editing `.env` will not turn it off. Log in with a
   real backend account to test real API/AI calls.
2. **Guest mode mocks AI too.** `/ai/*` is intercepted before the base URL choice.
3. **Unimplemented mock route = 404.** Any new request must be added to `mock-data.ts`.
4. **Mock data resets on reload.** Do not assume demo edits persist; persisted Zustand stores do.
5. **`useApiGet` dependency array is the refetch trigger.** Missing a filter/id means stale UI.
6. **StrictMode double-fetches in dev.** This is expected, not a bug.
7. **Vite env vars are read at startup.** Restart after `.env` changes.
8. **Global CSS can collide.** Search class names before introducing generic ones; avoid inline
   styles for anything reusable.
9. **All CSS must be imported in `main.tsx`.** A new file that is not imported silently does
   nothing.
10. **Route access has two layers.** `RequireRole` blocks navigation; the sidebar hides links.
    Update both.
11. **Do not edit `dist/` or `*.tsbuildinfo`.** They are generated/ignored.
12. **Do not add dependencies casually.** The app intentionally has a tiny dependency set.
13. **`apiFetch` parses JSON.** A backend endpoint returning plain text needs explicit handling.
14. **The API returns money as numbers.** Format at render time (`.toFixed(2)`), as existing
    pages do.
15. **Mock logout/account/import routes are not implemented.** Guest-mode failures there are
    expected; add the mock branch or implement the backend endpoint when the flow needs them.

---

## 12. Before you finish (frontend checklist)

- [ ] Changes are coherent across the frontend and any backend endpoint/contract they rely on.
- [ ] `npm run build` passes.
- [ ] The screen works in guest/mock mode and with loading/empty/error states.
- [ ] Role visibility matches `router.tsx` and `Sidebar.tsx`.
- [ ] New endpoints exist in `api.ts` **and** `mock-data.ts` with matching shapes.
- [ ] Styling uses existing tokens/classes and respects light/dark + canvas + animations toggle.
- [ ] No new dependency unless justified.
- [ ] No `.env`, `dist/`, `node_modules/`, or build-info files are staged.
- [ ] Copy and interaction match the surrounding product voice and patterns.
