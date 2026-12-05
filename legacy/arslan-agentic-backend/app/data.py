"""Read-only adapter to the application's existing ShopScope API."""

from collections import defaultdict
from typing import Any

import httpx


class StoreData:
    def __init__(self, api_url: str, bearer_token: str | None, timeout: float, snapshot: dict[str, Any] | None = None):
        self.api_url = api_url.rstrip("/")
        self.bearer_token = bearer_token
        self.timeout = timeout
        self.snapshot = snapshot

    async def _get(self, path: str) -> Any:
        if not self.api_url:
            raise RuntimeError("Live store data is not configured. Set SHOPSCOPES_API_URL to the existing ShopScope API root.")
        headers = {"Authorization": f"Bearer {self.bearer_token}"} if self.bearer_token else {}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(f"{self.api_url}{path}", headers=headers)
            response.raise_for_status()
            return response.json()

    async def low_stock(self) -> dict[str, Any]:
        if self.snapshot is not None:
            items = [p for p in self.snapshot.get("products", []) if p.get("is_active", True) and int(p.get("stock_quantity", 0)) <= int(p.get("min_threshold", 0))]
            return {"count": len(items), "items": [{"name": p.get("name"), "stock": p.get("stock_quantity"), "threshold": p.get("min_threshold")} for p in items[:25]], "truncated": len(items) > 25}
        items = await self._get("/products/low-stock")
        return {"count": len(items), "items": [{"name": p["name"], "stock": p["stock_quantity"], "threshold": p["min_threshold"]} for p in items[:25]], "truncated": len(items) > 25}

    async def inventory_value(self) -> dict[str, Any]:
        if self.snapshot is not None:
            products = [p for p in self.snapshot.get("products", []) if p.get("is_active", True)]
            return {"currency": "PKR", "sell_value": round(sum(float(p["sell_price"]) * int(p["stock_quantity"]) for p in products), 2), "product_count": len(products)}
        products = await self._get("/products")
        return {"currency": "PKR", "sell_value": round(sum(float(p["sell_price"]) * int(p["stock_quantity"]) for p in products), 2), "product_count": len(products)}

    async def sales_summary(self) -> dict[str, Any]:
        if self.snapshot is not None:
            sales, products, categories = self.snapshot.get("sales", []), self.snapshot.get("products", []), self.snapshot.get("categories", [])
            product_map = {p["id"]: p for p in products}
            category_map = {c["id"]: c["name"] for c in categories}
            by_category: dict[str, float] = defaultdict(float)
            by_product: dict[str, float] = defaultdict(float)
            for sale in sales:
                for item in sale.get("items", []):
                    p = product_map.get(item["product_id"], {})
                    by_category[category_map.get(p.get("category_id"), "Unknown")] += float(item["subtotal"])
                    by_product[item.get("product_name", p.get("name", "Unknown"))] += float(item["subtotal"])
            return {"sale_count": len(sales), "revenue": round(sum(float(s["total_amount"]) for s in sales), 2),
                    "revenue_by_category": sorted(by_category.items(), key=lambda x: x[1], reverse=True),
                    "top_products": sorted(by_product.items(), key=lambda x: x[1], reverse=True)[:10]}
        sales, products, categories = await self._get("/sales"), await self._get("/products"), await self._get("/categories")
        product_map = {p["id"]: p for p in products}
        category_map = {c["id"]: c["name"] for c in categories}
        by_category: dict[str, float] = defaultdict(float)
        by_product: dict[str, float] = defaultdict(float)
        for sale in sales:
            for item in sale.get("items", []):
                p = product_map.get(item["product_id"], {})
                by_category[category_map.get(p.get("category_id"), "Unknown")]+= float(item["subtotal"])
                by_product[item.get("product_name", p.get("name", "Unknown"))] += float(item["subtotal"])
        return {"sale_count": len(sales), "revenue": round(sum(float(s["total_amount"]) for s in sales), 2),
                "revenue_by_category": sorted(by_category.items(), key=lambda x: x[1], reverse=True),
                "top_products": sorted(by_product.items(), key=lambda x: x[1], reverse=True)[:10]}

    async def expense_summary(self) -> dict[str, Any]:
        if self.snapshot is not None:
            expenses = self.snapshot.get("expenses", [])
            by_category: dict[str, float] = defaultdict(float)
            for expense in expenses:
                by_category[expense["category"]] += float(expense["amount"])
            return {"entry_count": len(expenses), "total": round(sum(float(e["amount"]) for e in expenses), 2), "by_category": dict(by_category)}
        expenses = await self._get("/expenses")
        by_category: dict[str, float] = defaultdict(float)
        for expense in expenses:
            by_category[expense["category"]] += float(expense["amount"])
        return {"entry_count": len(expenses), "total": round(sum(float(e["amount"]) for e in expenses), 2), "by_category": dict(by_category)}

    async def purchase_summary(self) -> dict[str, Any]:
        if self.snapshot is not None:
            purchases = self.snapshot.get("purchases", [])
            return {"purchase_count": len(purchases), "purchases": purchases[-50:]}
        purchases = await self._get("/purchases")
        return {"purchase_count": len(purchases), "purchases": purchases[-50:]}
