"""Expense log (owner only)."""

from tests.factories import auth_header, create_user

EXPENSES = "/api/expenses"


async def login_as(db, role: str):
    user = await create_user(db, username=f"{role}-user", role=role)
    return auth_header(user)


def body(**changes) -> dict:
    data = {"category": "Rent", "amount": 5000.0, "description": "May rent", "date": "2026-05-01"}
    data.update(changes)
    return data


async def test_owner_creates_expense(client, db):
    headers = await login_as(db, "owner")
    response = await client.post(EXPENSES, json=body(), headers=headers)
    assert response.status_code == 201
    out = response.json()
    assert out["category"] == "Rent" and out["amount"] == 5000.0 and out["date"] == "2026-05-01"
    assert isinstance(out["created_by"], int)


async def test_cashier_cannot_create_or_list_expenses(client, db):
    headers = await login_as(db, "cashier")
    assert (await client.post(EXPENSES, json=body(), headers=headers)).status_code == 403
    assert (await client.get(EXPENSES, headers=headers)).status_code == 403


async def test_list_with_date_range_returns_only_matching_rows(client, db):
    headers = await login_as(db, "owner")
    for day in ("2026-04-30", "2026-05-01", "2026-05-15", "2026-06-01"):
        await client.post(EXPENSES, json=body(date=day), headers=headers)
    response = await client.get(
        EXPENSES, params={"date_from": "2026-05-01", "date_to": "2026-05-31"}, headers=headers
    )
    assert sorted(e["date"] for e in response.json()) == ["2026-05-01", "2026-05-15"]
    assert len((await client.get(EXPENSES, headers=headers)).json()) == 4


async def test_patch_changes_only_sent_fields(client, db):
    headers = await login_as(db, "owner")
    created = (await client.post(EXPENSES, json=body(), headers=headers)).json()
    response = await client.patch(
        f"{EXPENSES}/{created['id']}", json={"amount": 5500.0}, headers=headers
    )
    assert response.status_code == 200
    out = response.json()
    assert out["amount"] == 5500.0 and out["category"] == "Rent"
    assert out["description"] == "May rent"


async def test_patch_can_clear_description_but_not_required_fields(client, db):
    headers = await login_as(db, "owner")
    created = (await client.post(EXPENSES, json=body(), headers=headers)).json()
    url = f"{EXPENSES}/{created['id']}"
    cleared = await client.patch(url, json={"description": None}, headers=headers)
    assert cleared.status_code == 200 and cleared.json()["description"] is None
    assert (await client.patch(url, json={"amount": None}, headers=headers)).status_code == 422


async def test_delete_expense(client, db):
    headers = await login_as(db, "owner")
    created = (await client.post(EXPENSES, json=body(), headers=headers)).json()
    url = f"{EXPENSES}/{created['id']}"
    assert (await client.delete(url, headers=headers)).status_code == 204
    assert (await client.delete(url, headers=headers)).status_code == 404
    assert (await client.patch(url, json={"amount": 1}, headers=headers)).status_code == 404


async def test_invalid_amount_is_422(client, db):
    headers = await login_as(db, "owner")
    for amount in (0, -5):
        response = await client.post(EXPENSES, json=body(amount=amount), headers=headers)
        assert response.status_code == 422


async def test_cashier_cannot_patch_or_delete(client, db):
    owner = await login_as(db, "owner")
    created = (await client.post(EXPENSES, json=body(), headers=owner)).json()
    cashier = await login_as(db, "cashier")
    url = f"{EXPENSES}/{created['id']}"
    assert (await client.patch(url, json={"amount": 1}, headers=cashier)).status_code == 403
    assert (await client.delete(url, headers=cashier)).status_code == 403
