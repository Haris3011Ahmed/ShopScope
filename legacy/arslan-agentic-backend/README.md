# ShopScope agentic backend

FastAPI service for the existing `/api/ai/chat` and `/api/ai/projections/{topic_id}` frontend calls. Gemini is called only from this server. Chat uses Gemini function calling over current store data; projections use Gemini structured JSON output matching the frontend's `ProjectionInsight` response shape.

## Setup

From this directory, create a virtual environment, install `requirements.txt`, copy `.env.example` to `.env`, and enter the Google AI Studio key as `GEMINI_API_KEY`. Keep that key in this server-side `.env`; never put it in a `VITE_*` variable.

In the current mock setup, leave `SHOPSCOPES_API_URL` blank. The frontend sends its current in-memory mock products, sales, expenses, categories, and purchases with AI requests, so Gemini tools can analyze the demo data shown in the app. Non-AI requests continue using the existing mock implementation. For a later non-mock setup, set `SHOPSCOPES_API_URL` to the ShopScope API root so the agent can read live backend data.

Run with `uvicorn app.main:app --host 0.0.0.0 --port 8010` from this directory. Keep `VITE_MOCK_MODE=true` in the frontend `.env` and add:

```dotenv
VITE_AGENTIC_API_URL=http://localhost:8010/api
```

Restart Vite after changing this value. Other app features remain in mock mode. Do not commit either `.env` file.

## Implemented endpoints

- `POST /api/ai/chat` accepts `{ "message": "...", "history": [{"role":"user|assistant","text":"..."}] }` and returns `{ "reply": "...", "tool_calls": [...] }`.
- `POST /api/ai/projections/{topic_id}` supports the nine IDs defined by the frontend and returns the expected structured insight object.
- `GET /health` reports service/model configuration without exposing credentials.

In mock mode, data tools use the snapshot supplied by the frontend; outside mock mode they can read `/products`, `/products/low-stock`, `/categories`, `/sales`, `/expenses`, and `/purchases` through the configured API. No data is written by the AI service.
