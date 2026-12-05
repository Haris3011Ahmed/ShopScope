import asyncio
import json
import logging
from typing import Any, Literal

from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request, Response
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from .data import StoreData
from .settings import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agentic_backend")
settings = get_settings()
app = FastAPI(title="ShopScope Agentic Backend", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=True, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=6000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6000)
    history: list[HistoryMessage] = Field(default_factory=list)
    store_context: dict[str, Any] | None = None


class Action(BaseModel):
    action: str
    rationale: str
    confidence_score: float = Field(ge=0, le=1)
    estimated_impact: str


class Projection(BaseModel):
    topic: str
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    points_of_concern: list[str]
    opportunities: list[str]
    actions: list[Action]


TOPICS = {
    "growth-opportunities": "Growth Opportunities",
    "risk-assessment": "Risk Assessment",
    "cash-flow-health": "Cash Flow Health",
    "inventory-health": "Inventory Health",
    "pricing-strategy": "Pricing Strategy",
    "expansion-readiness": "Expansion Readiness",
    "seasonal-demand-forecasting": "Seasonal Demand Forecasting",
    "supplier-reorder-optimization": "Supplier & Reorder Optimization",
    "customer-basket-cross-sell": "Customer Basket & Cross-Sell",
}

TOOLS = [
    {"name": "get_low_stock_items", "description": "Read active products at or below their stock threshold.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "get_inventory_value", "description": "Calculate current inventory value at selling prices.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "get_sales_summary", "description": "Read sales totals, category revenue, and top products from sales history.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "get_expense_summary", "description": "Read logged expense totals and category breakdown.", "parameters": {"type": "OBJECT", "properties": {}}},
    {"name": "get_purchase_summary", "description": "Read recent purchase and supplier history.", "parameters": {"type": "OBJECT", "properties": {}}},
]


def get_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY is not configured on the agentic backend.")
    return genai.Client(api_key=settings.gemini_api_key)


def get_store(authorization: str | None, snapshot: dict[str, Any] | None = None) -> StoreData:
    token = authorization.removeprefix("Bearer ") if authorization and authorization.startswith("Bearer ") else None
    return StoreData(settings.shopscope_api_url, token, settings.request_timeout_seconds, snapshot)


async def run_tool(store: StoreData, name: str) -> Any:
    funcs = {
        "get_low_stock_items": store.low_stock,
        "get_inventory_value": store.inventory_value,
        "get_sales_summary": store.sales_summary,
        "get_expense_summary": store.expense_summary,
        "get_purchase_summary": store.purchase_summary,
    }
    try:
        return await funcs[name]()
    except (httpx_error_types()) as exc:
        logger.warning("Store data tool %s failed: %s", name, exc)
        return {"error": "Could not read store data. Confirm SHOPSCOPES_API_URL and the user's access token."}
    except RuntimeError as exc:
        return {"error": str(exc)}


def httpx_error_types():
    import httpx
    return (httpx.HTTPError,)


async def generate(client: genai.Client, contents: list[Any], config: types.GenerateContentConfig):
    # Unary generation supports the explicit agent tool cycle used here.
    return await asyncio.to_thread(client.models.generate_content, model=settings.gemini_model, contents=contents, config=config)


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.gemini_model, "gemini_configured": bool(settings.gemini_api_key), "store_data_configured": bool(settings.shopscope_api_url)}


@app.post("/api/ai/chat")
async def chat(payload: ChatRequest, authorization: str | None = Header(default=None)):
    client, store = get_client(), get_store(authorization, payload.store_context)
    history = payload.history[-settings.max_history_messages:]
    contents: list[Any] = [types.Content(role="user" if m.role == "user" else "model", parts=[types.Part.from_text(text=m.text)]) for m in history]
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=payload.message)]))
    config = types.GenerateContentConfig(
        system_instruction=("You are ShopScope, an assistant for a small retail store owner. Use the provided read-only functions to fetch current store data before answering questions about this store. Never invent missing data; say when data could not be loaded or is insufficient. Give concise, practical answers in the store's currency (PKR). Do not claim to perform changes."),
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**tool) for tool in TOOLS])],
        temperature=0.3,
    )
    chips = []
    try:
        for _ in range(4):
            response = await generate(client, contents, config)
            candidate = response.candidates[0] if response.candidates else None
            if candidate is None or candidate.content is None:
                raise RuntimeError("Gemini returned an empty response")
            contents.append(candidate.content)
            calls = [part.function_call for part in candidate.content.parts if part.function_call]
            if not calls:
                return {"reply": response.text or "I couldn't form a response. Please try again.", "tool_calls": chips}
            # Function calls in one Gemini response are independent. Run their
            # store reads together so response time is bounded by the slowest
            # read instead of the sum of all read times.
            results = await asyncio.gather(*(run_tool(store, call.name) for call in calls))
            for call, result in zip(calls, results):
                label = {"get_low_stock_items": "Low stock items", "get_inventory_value": "Inventory value", "get_sales_summary": "Sales summary", "get_expense_summary": "Expense summary", "get_purchase_summary": "Purchase history"}.get(call.name, call.name)
                summary = result.get("error") or "Retrieved current store data"
                chips.append({"name": call.name, "label": label, "resultSummary": summary if isinstance(summary, str) else "Retrieved current store data"})
                contents.append(types.Content(role="user", parts=[types.Part.from_function_response(name=call.name, response={"result": result})]))
        raise RuntimeError("Gemini exceeded the tool-call limit")
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Chat generation failed")
        raise HTTPException(status_code=502, detail="AI response failed. Check Gemini configuration and API availability.") from exc


@app.post("/api/ai/projections/{topic_id}", response_model=Projection)
async def projection(topic_id: str, request_body: dict[str, Any] | None = Body(default=None), authorization: str | None = Header(default=None)):
    if topic_id not in TOPICS:
        raise HTTPException(status_code=404, detail="Unknown projection topic")
    client, store = get_client(), get_store(authorization, (request_body or {}).get("store_context"))
    try:
        context = {}
        for name in ("get_low_stock_items", "get_inventory_value", "get_sales_summary", "get_expense_summary", "get_purchase_summary"):
            context[name] = await run_tool(store, name)
        prompt = (f"Create a data-grounded retail business projection for topic: {TOPICS[topic_id]}. "
                  "Use only the data supplied below. Clearly state when sample size or unavailable data limits confidence. "
                  "Return useful, specific and cautious recommendations. confidence_score must be from 0 to 1. "
                  f"Store data (JSON): {json.dumps(context, ensure_ascii=False)}")
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=Projection.model_json_schema(),
                temperature=0.3,
            ),
        )
        result = Projection.model_validate_json(response.text or "{}")
        result.topic = topic_id
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Projection generation failed for %s", topic_id)
        raise HTTPException(status_code=502, detail="Projection generation failed. Check Gemini configuration and API availability.") from exc


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_existing_api(path: str, request: Request):
    """Forward the app's existing non-AI API traffic to keep the UI's API root intact."""
    if not settings.shopscope_api_url:
        raise HTTPException(status_code=503, detail="Set SHOPSCOPES_API_URL to the existing ShopScope API root.")
    import httpx
    target = f"{settings.shopscope_api_url.rstrip('/')}/{path}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in {"host", "content-length", "connection"}}
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        try:
            upstream = await client.request(request.method, target, params=request.query_params, content=await request.body(), headers=headers)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="Could not reach the existing ShopScope API.") from exc
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in {"content-encoding", "content-length", "transfer-encoding", "connection"}}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers, media_type=upstream.headers.get("content-type"))
