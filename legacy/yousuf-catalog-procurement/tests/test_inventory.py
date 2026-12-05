"""Tests for products, categories, role-based views and image upload."""

import pytest
from sqlalchemy import select

from app.core import file_storage
from app.core.config import settings
from app.models import Product
from tests.factories import auth_header, create_category, create_product, create_user

PRODUCTS = "/api/products"
CATEGORIES = "/api/categories"

FULL_KEYS = {
    "id",
    "name",
    "category_id",
    "image_path",
    "cost_price",
    "sell_price",
    "stock_quantity",
    "min_threshold",
    "is_active",
}
SALE_KEYS = {"id", "name", "sell_price", "stock_quantity", "image_path"}

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"pretend-this-is-image-data"
JPG_BYTES = b"\xff\xd8\xff\xe0" + b"pretend-this-is-jpeg-data"


async def login_as(db, role: str):
    user = await create_user(db, username=f"{role}-user", role=role)
    return auth_header(user)


def new_product_body(category_id: int, **changes) -> dict:
    body = {
        "name": "Lipton 95g",
        "category_id": category_id,
        "cost_price": 185.0,
        "sell_price": 210.0,
        "stock_quantity": 60,
        "min_threshold": 10,
    }
    body.update(changes)
    return body


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    """Send uploaded images to a throwaway folder instead of the real uploads folder."""
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    return tmp_path


# ---------- creating products ----------


async def test_stock_keeper_creates_product_with_full_fields(client, db):
    category = await create_category(db)
    headers = await login_as(db, "stock_keeper")
    response = await client.post(PRODUCTS, json=new_product_body(category.id), headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body.pop("id"), int)
    assert body == {
        "name": "Lipton 95g",
        "category_id": category.id,
        "image_path": None,
        "cost_price": 185.0,
        "sell_price": 210.0,
        "stock_quantity": 60,
        "min_threshold": 10,
        "is_active": True,
    }


async def test_owner_can_create_product(client, db):
    category = await create_category(db)
    headers = await login_as(db, "owner")
    response = await client.post(PRODUCTS, json=new_product_body(category.id), headers=headers)
    assert response.status_code == 201


async def test_cashier_cannot_create_product(client, db):
    category = await create_category(db)
    headers = await login_as(db, "cashier")
    response = await client.post(PRODUCTS, json=new_product_body(category.id), headers=headers)
    assert response.status_code == 403


async def test_create_with_unknown_category_is_400(client, db):
    headers = await login_as(db, "owner")
    response = await client.post(PRODUCTS, json=new_product_body(99999), headers=headers)
    assert response.status_code == 400
    assert response.json() == {"detail": "Category does not exist"}


@pytest.mark.parametrize(
    "changes",
    [
        {"sell_price": -1},
        {"cost_price": -5},
        {"stock_quantity": -1},
        {"min_threshold": -1},
        {"name": ""},
    ],
)
async def test_invalid_product_bodies_are_422(client, db, changes):
    category = await create_category(db)
    headers = await login_as(db, "owner")
    body = new_product_body(category.id, **changes)
    response = await client.post(PRODUCTS, json=body, headers=headers)
    assert response.status_code == 422


async def test_create_without_sell_price_is_422(client, db):
    category = await create_category(db)
    headers = await login_as(db, "owner")
    body = new_product_body(category.id)
    del body["sell_price"]
    response = await client.post(PRODUCTS, json=body, headers=headers)
    assert response.status_code == 422


# ---------- role-dependent views ----------


async def test_cashier_list_has_no_cost_price_or_min_threshold(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="A")
    await create_product(db, category.id, name="B")
    headers = await login_as(db, "cashier")
    response = await client.get(PRODUCTS, headers=headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 2
    for item in items:
        assert "cost_price" not in item
        assert "min_threshold" not in item
        assert set(item) == SALE_KEYS


@pytest.mark.parametrize("role", ["owner", "stock_keeper"])
async def test_owner_and_stock_keeper_list_has_cost_price(client, db, role):
    category = await create_category(db)
    await create_product(db, category.id, cost_price=320.0)
    headers = await login_as(db, role)
    response = await client.get(PRODUCTS, headers=headers)
    assert response.status_code == 200
    item = response.json()[0]
    assert item["cost_price"] == 320.0
    assert set(item) == FULL_KEYS


async def test_cashier_get_one_product_hides_cost(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "cashier")
    response = await client.get(f"{PRODUCTS}/{product.id}", headers=headers)
    assert response.status_code == 200
    assert set(response.json()) == SALE_KEYS


async def test_owner_get_one_product_shows_everything(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    response = await client.get(f"{PRODUCTS}/{product.id}", headers=headers)
    assert response.status_code == 200
    assert set(response.json()) == FULL_KEYS


async def test_unknown_product_is_404(client, db):
    headers = await login_as(db, "owner")
    assert (await client.get(f"{PRODUCTS}/99999", headers=headers)).status_code == 404


async def test_inactive_product_hidden_from_cashier_but_visible_to_owner(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, is_active=False)
    cashier = await login_as(db, "cashier")
    owner = await login_as(db, "owner")
    assert (await client.get(f"{PRODUCTS}/{product.id}", headers=cashier)).status_code == 404
    seen = await client.get(f"{PRODUCTS}/{product.id}", headers=owner)
    assert seen.status_code == 200
    assert seen.json()["is_active"] is False


async def test_requests_without_a_token_are_401(client):
    assert (await client.get(PRODUCTS)).status_code == 401
    assert (await client.get(f"{PRODUCTS}/low-stock")).status_code == 401
    assert (await client.get(CATEGORIES)).status_code == 401


# ---------- filters ----------


async def test_list_hides_inactive_unless_owner_asks(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="Active one")
    await create_product(db, category.id, name="Retired one", is_active=False)
    owner = await login_as(db, "owner")
    cashier = await login_as(db, "cashier")

    default = await client.get(PRODUCTS, headers=owner)
    assert [p["name"] for p in default.json()] == ["Active one"]

    with_inactive = await client.get(f"{PRODUCTS}?include_inactive=true", headers=owner)
    assert [p["name"] for p in with_inactive.json()] == ["Active one", "Retired one"]

    sneaky = await client.get(f"{PRODUCTS}?include_inactive=true", headers=cashier)
    assert [p["name"] for p in sneaky.json()] == ["Active one"]


async def test_filter_by_category(client, db):
    tea = await create_category(db, "Tea")
    oil = await create_category(db, "Oil")
    await create_product(db, tea.id, name="Tapal")
    await create_product(db, oil.id, name="Dalda")
    headers = await login_as(db, "owner")
    response = await client.get(f"{PRODUCTS}?category_id={oil.id}", headers=headers)
    assert [p["name"] for p in response.json()] == ["Dalda"]


async def test_search_is_case_insensitive_and_matches_part_of_name(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="Tapal Danedar")
    await create_product(db, category.id, name="Lipton")
    headers = await login_as(db, "cashier")
    response = await client.get(f"{PRODUCTS}?search=DANE", headers=headers)
    assert [p["name"] for p in response.json()] == ["Tapal Danedar"]


async def test_search_treats_percent_sign_literally(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="Tapal")
    await create_product(db, category.id, name="Sale 50% off")
    headers = await login_as(db, "owner")
    response = await client.get(f"{PRODUCTS}?search=%25", headers=headers)  # %25 is "%"
    assert [p["name"] for p in response.json()] == ["Sale 50% off"]


async def test_low_stock_only_uses_less_than_or_equal(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="At limit", stock_quantity=5, min_threshold=5)
    await create_product(db, category.id, name="Above", stock_quantity=6, min_threshold=5)
    await create_product(db, category.id, name="Empty", stock_quantity=0, min_threshold=3)
    await create_product(db, category.id, name="Plenty", stock_quantity=10, min_threshold=2)
    headers = await login_as(db, "owner")
    response = await client.get(f"{PRODUCTS}?low_stock_only=true", headers=headers)
    assert sorted(p["name"] for p in response.json()) == ["At limit", "Empty"]


async def test_low_stock_route_matches_the_flag_and_respects_roles(client, db):
    category = await create_category(db)
    await create_product(db, category.id, name="Low", stock_quantity=1, min_threshold=5)
    await create_product(db, category.id, name="Fine", stock_quantity=50, min_threshold=5)
    owner = await login_as(db, "owner")
    cashier = await login_as(db, "cashier")

    as_owner = await client.get(f"{PRODUCTS}/low-stock", headers=owner)
    assert [p["name"] for p in as_owner.json()] == ["Low"]
    assert "min_threshold" in as_owner.json()[0]

    as_cashier = await client.get(f"{PRODUCTS}/low-stock", headers=cashier)
    assert [p["name"] for p in as_cashier.json()] == ["Low"]
    assert set(as_cashier.json()[0]) == SALE_KEYS


# ---------- editing ----------


async def test_stock_keeper_can_edit_name_and_price(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=10)
    headers = await login_as(db, "stock_keeper")
    response = await client.patch(
        f"{PRODUCTS}/{product.id}", json={"name": "Renamed", "sell_price": 400.0}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    assert response.json()["sell_price"] == 400.0
    assert response.json()["stock_quantity"] == 10


async def test_patch_with_stock_quantity_is_rejected_and_stock_unchanged(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=10)
    headers = await login_as(db, "owner")
    response = await client.patch(
        f"{PRODUCTS}/{product.id}", json={"stock_quantity": 999}, headers=headers
    )
    assert response.status_code == 400
    await db.refresh(product)
    assert product.stock_quantity == 10


async def test_cashier_cannot_edit_product(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "cashier")
    response = await client.patch(f"{PRODUCTS}/{product.id}", json={"name": "X"}, headers=headers)
    assert response.status_code == 403


async def test_patch_unknown_product_is_404(client, db):
    headers = await login_as(db, "owner")
    response = await client.patch(f"{PRODUCTS}/99999", json={"name": "X"}, headers=headers)
    assert response.status_code == 404


async def test_patch_to_unknown_category_is_400(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    response = await client.patch(
        f"{PRODUCTS}/{product.id}", json={"category_id": 99999}, headers=headers
    )
    assert response.status_code == 400


async def test_patch_ignores_null_values_and_empty_bodies(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, name="Keep me", sell_price=355.0)
    headers = await login_as(db, "owner")
    empty = await client.patch(f"{PRODUCTS}/{product.id}", json={}, headers=headers)
    nulls = await client.patch(
        f"{PRODUCTS}/{product.id}", json={"name": None, "sell_price": None}, headers=headers
    )
    for response in (empty, nulls):
        assert response.status_code == 200
        assert response.json()["name"] == "Keep me"
        assert response.json()["sell_price"] == 355.0


# ---------- deleting (soft) ----------


async def test_delete_sets_inactive_and_keeps_the_row(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    product_id = product.id
    headers = await login_as(db, "stock_keeper")
    response = await client.delete(f"{PRODUCTS}/{product_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    # Ask the database directly, not the API:
    row = await db.execute(select(Product.is_active).where(Product.id == product_id))
    assert row.scalar_one() is False


async def test_delete_twice_is_fine_and_unknown_is_404(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    assert (await client.delete(f"{PRODUCTS}/{product.id}", headers=headers)).status_code == 200
    assert (await client.delete(f"{PRODUCTS}/{product.id}", headers=headers)).status_code == 200
    assert (await client.delete(f"{PRODUCTS}/99999", headers=headers)).status_code == 404


async def test_cashier_cannot_delete_product(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "cashier")
    assert (await client.delete(f"{PRODUCTS}/{product.id}", headers=headers)).status_code == 403


# ---------- categories ----------


async def test_stock_keeper_creates_category(client, db):
    headers = await login_as(db, "stock_keeper")
    response = await client.post(CATEGORIES, json={"name": "Snacks"}, headers=headers)
    assert response.status_code == 201
    assert response.json()["name"] == "Snacks"
    assert isinstance(response.json()["id"], int)


async def test_any_logged_in_user_lists_categories_sorted_by_name(client, db):
    await create_category(db, "Tea")
    await create_category(db, "Oil")
    headers = await login_as(db, "cashier")
    response = await client.get(CATEGORIES, headers=headers)
    assert response.status_code == 200
    assert [c["name"] for c in response.json()] == ["Oil", "Tea"]
    assert set(response.json()[0]) == {"id", "name"}


async def test_duplicate_category_name_is_400_ignoring_case(client, db):
    headers = await login_as(db, "owner")
    first = await client.post(CATEGORIES, json={"name": "Snacks"}, headers=headers)
    second = await client.post(CATEGORIES, json={"name": "snacks"}, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 400
    assert second.json() == {"detail": "Category already exists"}


async def test_cashier_cannot_create_category(client, db):
    headers = await login_as(db, "cashier")
    response = await client.post(CATEGORIES, json={"name": "Snacks"}, headers=headers)
    assert response.status_code == 403


async def test_empty_category_name_is_422(client, db):
    headers = await login_as(db, "owner")
    response = await client.post(CATEGORIES, json={"name": ""}, headers=headers)
    assert response.status_code == 422


# ---------- images ----------


async def test_upload_image_updates_path_and_saves_file(client, db, upload_dir):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "stock_keeper")
    response = await client.post(
        f"{PRODUCTS}/{product.id}/image",
        files={"file": ("photo.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["image_path"] == f"uploads/products/{product.id}.png"
    saved = upload_dir / "products" / f"{product.id}.png"
    assert saved.read_bytes() == PNG_BYTES
    await db.refresh(product)
    assert product.image_path == f"uploads/products/{product.id}.png"


async def test_uploading_a_different_type_replaces_the_old_file(client, db, upload_dir):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    url = f"{PRODUCTS}/{product.id}/image"
    await client.post(url, files={"file": ("a.png", PNG_BYTES, "image/png")}, headers=headers)
    second = await client.post(
        url, files={"file": ("b.jpg", JPG_BYTES, "image/jpeg")}, headers=headers
    )
    assert second.json()["image_path"] == f"uploads/products/{product.id}.jpg"
    assert not (upload_dir / "products" / f"{product.id}.png").exists()
    assert (upload_dir / "products" / f"{product.id}.jpg").exists()


async def test_file_that_is_not_an_image_is_rejected_even_with_png_name(client, db, upload_dir):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    response = await client.post(
        f"{PRODUCTS}/{product.id}/image",
        files={"file": ("evil.png", b"just some text, not an image", "image/png")},
        headers=headers,
    )
    assert response.status_code == 400
    assert not (upload_dir / "products").exists()


async def test_oversized_image_is_413(client, db, upload_dir, monkeypatch):
    monkeypatch.setattr(file_storage, "MAX_IMAGE_BYTES", 10)
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    response = await client.post(
        f"{PRODUCTS}/{product.id}/image",
        files={"file": ("big.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert response.status_code == 413


async def test_cashier_cannot_upload_and_unknown_product_is_404(client, db, upload_dir):
    category = await create_category(db)
    product = await create_product(db, category.id)
    cashier = await login_as(db, "cashier")
    owner = await login_as(db, "owner")
    files = {"file": ("photo.png", PNG_BYTES, "image/png")}
    forbidden = await client.post(f"{PRODUCTS}/{product.id}/image", files=files, headers=cashier)
    missing = await client.post(f"{PRODUCTS}/99999/image", files=files, headers=owner)
    assert forbidden.status_code == 403
    assert missing.status_code == 404
