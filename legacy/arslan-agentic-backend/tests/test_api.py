import pytest
from fastapi.testclient import TestClient

from app.data import StoreData
from app.main import app


def test_health_reports_service_configuration():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "gemini_configured" in response.json()


def test_chat_rejects_empty_message_without_calling_provider():
    response = TestClient(app).post("/api/ai/chat", json={"message": ""})

    assert response.status_code == 422


def test_unknown_projection_topic_returns_not_found_without_calling_provider():
    response = TestClient(app).post("/api/ai/projections/not-a-topic", json={})

    assert response.status_code == 404
    assert response.json()["detail"] == "Unknown projection topic"


@pytest.mark.asyncio
async def test_snapshot_low_stock_excludes_inactive_products():
    store = StoreData(
        api_url="",
        bearer_token=None,
        timeout=1,
        snapshot={
            "products": [
                {"name": "Tea", "stock_quantity": 2, "min_threshold": 3},
                {"name": "Coffee", "stock_quantity": 1, "min_threshold": 4, "is_active": False},
            ]
        },
    )

    assert await store.low_stock() == {
        "count": 1,
        "items": [{"name": "Tea", "stock": 2, "threshold": 3}],
        "truncated": False,
    }


@pytest.mark.asyncio
async def test_snapshot_inventory_value_uses_only_active_products():
    store = StoreData(
        api_url="",
        bearer_token=None,
        timeout=1,
        snapshot={
            "products": [
                {"sell_price": "12.50", "stock_quantity": 2},
                {"sell_price": "90", "stock_quantity": 10, "is_active": False},
            ]
        },
    )

    assert await store.inventory_value() == {
        "currency": "PKR",
        "sell_value": 25.0,
        "product_count": 1,
    }
