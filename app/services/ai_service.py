"""Gemini-backed, read-only store assistant and projection service."""
import json
from collections import defaultdict
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy import select, func

from app.models import Category, Expense, Product, Purchase, Sale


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
TOOL_LABELS = {
    "get_low_stock_items": "Low stock items",
    "get_inventory_value": "Inventory value",
    "get_sales_summary": "Sales summary",
    "get_expense_summary": "Expense summary",
    "get_purchase_summary": "Purchase history",
}
TOOL_DECLARATIONS = [
    {"name": name, "description": description, "parameters": {"type": "OBJECT", "properties": {}}}
    for name, description in [
        ("get_low_stock_items", "Read active products at or below their stock threshold."),
        ("get_inventory_value", "Calculate current inventory value at selling prices."),
        ("get_sales_summary", "Read sales totals, category revenue, and top products from sales history."),
        ("get_expense_summary", "Read logged expense totals and category breakdown."),
        ("get_purchase_summary", "Read recent purchase and supplier history."),
    ]
]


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


def _client():
    key = __import__("os").getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Gemini is not configured. Add GEMINI_API_KEY to the server environment.")
    return genai.Client(api_key=key)


def _model():
    import os
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def store_snapshot(db):
    products = list(db.session.execute(select(Product).where(Product.is_active.is_(True))).scalars().all())
    categories = {c.id: c.name for c in db.session.execute(select(Category)).scalars().all()}
    sales = list(db.session.execute(select(Sale).order_by(Sale.created_at)).scalars().all())
    expenses = list(db.session.execute(select(Expense).order_by(Expense.date)).scalars().all())
    purchases = list(db.session.execute(select(Purchase).order_by(Purchase.created_at.desc()).limit(50)).scalars().all())
    low = [{"name": p.name, "stock": p.stock_quantity, "threshold": p.min_threshold}
           for p in products if p.stock_quantity <= p.min_threshold]
    inventory = {"currency": "PKR", "sell_value": round(sum(float(p.sell_price) * p.stock_quantity for p in products), 2),
                 "product_count": len(products)}
    by_category, by_product = defaultdict(float), defaultdict(float)
    for sale in sales:
        for item in sale.items:
            product = item.product
            category = categories.get(product.category_id, "Unknown") if product else "Unknown"
            name = product.name if product else f"Product #{item.product_id}"
            by_category[category] += float(item.subtotal)
            by_product[name] += float(item.subtotal)
    sales_summary = {
        "sale_count": len(sales),
        "revenue": round(sum(float(s.total_amount) for s in sales), 2),
        "revenue_by_category": sorted(by_category.items(), key=lambda x: x[1], reverse=True),
        "top_products": sorted(by_product.items(), key=lambda x: x[1], reverse=True)[:10],
    }
    expense_categories = defaultdict(float)
    for expense in expenses:
        expense_categories[expense.category] += float(expense.amount)
    expense_summary = {"entry_count": len(expenses),
                       "total": round(sum(float(e.amount) for e in expenses), 2),
                       "by_category": dict(expense_categories)}
    purchase_rows = [{"product": (db.session.get(Product, x.product_id).name if db.session.get(Product, x.product_id) else f"Product #{x.product_id}"),
                      "quantity": x.quantity, "unit_cost": float(x.unit_cost), "supplier": x.supplier,
                      "date": x.created_at.isoformat() if x.created_at else None}
                     for x in purchases]
    return {
        "get_low_stock_items": {"count": len(low), "items": low[:25], "truncated": len(low) > 25},
        "get_inventory_value": inventory,
        "get_sales_summary": sales_summary,
        "get_expense_summary": expense_summary,
        "get_purchase_summary": {"purchase_count": len(purchases), "purchases": purchase_rows},
    }


def chat(db, message: str, history: list[dict[str, str]]):
    client = _client()
    snapshot = store_snapshot(db)
    contents = []
    for item in history[-20:]:
        role = item.get("role")
        text = item.get("text", "")
        if role in ("user", "assistant") and isinstance(text, str):
            contents.append(types.Content(role="user" if role == "user" else "model",
                                          parts=[types.Part.from_text(text=text[:6000])]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))
    config = types.GenerateContentConfig(
        system_instruction=("You are ShopScope, an assistant for a small retail store owner. "
            "Use the provided read-only functions to fetch current store data before answering questions about this store. "
            "Never invent missing data; say when data could not be loaded or is insufficient. "
            "Give concise, practical answers in the store's currency (PKR). Do not claim to perform changes."),
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**tool) for tool in TOOL_DECLARATIONS])],
        temperature=0.3,
    )
    chips = []
    for _ in range(4):
        response = client.models.generate_content(model=_model(), contents=contents, config=config)
        candidate = response.candidates[0] if response.candidates else None
        if candidate is None or candidate.content is None:
            raise RuntimeError("Gemini returned an empty response.")
        contents.append(candidate.content)
        calls = [part.function_call for part in candidate.content.parts if part.function_call]
        if not calls:
            return {"reply": response.text or "I couldn't form a response. Please try again.", "tool_calls": chips}
        for call in calls:
            result = snapshot.get(call.name, {"error": "Unknown read-only data tool."})
            chips.append({"name": call.name, "label": TOOL_LABELS.get(call.name, call.name),
                          "resultSummary": "Retrieved current store data"})
            contents.append(types.Content(role="user", parts=[
                types.Part.from_function_response(name=call.name, response={"result": result})
            ]))
    raise RuntimeError("Gemini exceeded the tool-call limit.")


def projection(db, topic_id: str):
    if topic_id not in TOPICS:
        raise KeyError(topic_id)
    client = _client()
    context = store_snapshot(db)
    prompt = (f"Create a data-grounded retail business projection for topic: {TOPICS[topic_id]}. "
              "Use only the data supplied below. Clearly state when sample size or unavailable data limits confidence. "
              "Return useful, specific and cautious recommendations. confidence_score must be from 0 to 1. "
              f"Store data (JSON): {json.dumps(context, ensure_ascii=False)}")
    response = client.models.generate_content(
        model=_model(), contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=Projection.model_json_schema(),
            temperature=0.3,
        ),
    )
    result = Projection.model_validate_json(response.text or "{}")
    result.topic = topic_id
    return result.model_dump()
