"""Tests for /api/users (owner only)."""

import pytest
from sqlalchemy import select

from app.models import User
from tests.factories import auth_header, create_user

URL = "/api/users"

NEW_STAFF = {
    "username": "sara",
    "password": "sara-pass-1",
    "full_name": "Sara Ahmed",
    "role": "cashier",
}


# ---------- create ----------


async def test_owner_can_create_user(client, db):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.post(URL, json=NEW_STAFF, headers=auth_header(owner))
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body.pop("id"), int)
    assert body == {
        "username": "sara",
        "full_name": "Sara Ahmed",
        "role": "cashier",
        "is_active": True,
    }


async def test_new_user_can_log_in(client, db):
    owner = await create_user(db, username="boss", role="owner")
    await client.post(URL, json=NEW_STAFF, headers=auth_header(owner))
    login = await client.post(
        "/api/auth/login", json={"username": "sara", "password": "sara-pass-1"}
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "cashier"


async def test_password_is_stored_hashed(client, db):
    owner = await create_user(db, username="boss", role="owner")
    await client.post(URL, json=NEW_STAFF, headers=auth_header(owner))
    saved = (await db.execute(select(User).where(User.username == "sara"))).scalar_one()
    assert saved.hashed_password != "sara-pass-1"
    assert saved.hashed_password.startswith("$2")  # bcrypt hashes start like this


@pytest.mark.parametrize("role", ["cashier", "stock_keeper"])
async def test_non_owner_cannot_create_user(client, db, role):
    user = await create_user(db, username="staff", role=role)
    response = await client.post(URL, json=NEW_STAFF, headers=auth_header(user))
    assert response.status_code == 403


async def test_duplicate_username_is_400(client, db):
    owner = await create_user(db, username="boss", role="owner")
    first = await client.post(URL, json=NEW_STAFF, headers=auth_header(owner))
    second = await client.post(URL, json=NEW_STAFF, headers=auth_header(owner))
    assert first.status_code == 201
    assert second.status_code == 400
    assert second.json() == {"detail": "Username already taken"}


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "short"},
        {"role": "boss"},
        {"full_name": ""},
        {"username": "a b c"},
        {"username": "ab"},
    ],
)
async def test_invalid_create_bodies_are_422(client, db, changes):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.post(
        URL, json={**NEW_STAFF, **changes}, headers=auth_header(owner)
    )
    assert response.status_code == 422


# ---------- list ----------


async def test_owner_can_list_users(client, db):
    owner = await create_user(db, username="boss", role="owner")
    await create_user(db, username="c1", role="cashier")
    await create_user(db, username="k1", role="stock_keeper")
    response = await client.get(URL, headers=auth_header(owner))
    assert response.status_code == 200
    users = response.json()
    assert [u["username"] for u in users] == ["boss", "c1", "k1"]
    for u in users:
        assert set(u) == {"id", "username", "full_name", "role", "is_active"}


@pytest.mark.parametrize("role", ["cashier", "stock_keeper"])
async def test_non_owner_cannot_list_users(client, db, role):
    user = await create_user(db, username="staff", role=role)
    response = await client.get(URL, headers=auth_header(user))
    assert response.status_code == 403


async def test_requests_without_a_token_are_401(client):
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json=NEW_STAFF)).status_code == 401
    assert (await client.patch(f"{URL}/1", json={"role": "owner"})).status_code == 401


# ---------- patch ----------


async def test_patch_changes_the_role(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", role="cashier")
    response = await client.patch(
        f"{URL}/{staff.id}", json={"role": "stock_keeper"}, headers=auth_header(owner)
    )
    assert response.status_code == 200
    assert response.json()["role"] == "stock_keeper"
    assert response.json()["username"] == "c1"


async def test_patch_changes_name_and_active_together(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", role="cashier")
    response = await client.patch(
        f"{URL}/{staff.id}",
        json={"full_name": "Chaudhry One", "is_active": False},
        headers=auth_header(owner),
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Chaudhry One"
    assert response.json()["is_active"] is False


async def test_deactivated_user_can_no_longer_log_in(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", password="staffpass1", role="cashier")
    before = await client.post(
        "/api/auth/login", json={"username": "c1", "password": "staffpass1"}
    )
    assert before.status_code == 200
    await client.patch(
        f"{URL}/{staff.id}", json={"is_active": False}, headers=auth_header(owner)
    )
    after = await client.post(
        "/api/auth/login", json={"username": "c1", "password": "staffpass1"}
    )
    assert after.status_code == 401


async def test_patch_unknown_user_is_404(client, db):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.patch(
        f"{URL}/99999", json={"role": "cashier"}, headers=auth_header(owner)
    )
    assert response.status_code == 404


async def test_patch_with_invalid_role_is_422(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", role="cashier")
    response = await client.patch(
        f"{URL}/{staff.id}", json={"role": "boss"}, headers=auth_header(owner)
    )
    assert response.status_code == 422


async def test_owner_cannot_deactivate_themselves(client, db):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.patch(
        f"{URL}/{owner.id}", json={"is_active": False}, headers=auth_header(owner)
    )
    assert response.status_code == 400


async def test_owner_cannot_change_their_own_role(client, db):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.patch(
        f"{URL}/{owner.id}", json={"role": "cashier"}, headers=auth_header(owner)
    )
    assert response.status_code == 400


async def test_owner_can_send_their_own_unchanged_values(client, db):
    owner = await create_user(db, username="boss", role="owner")
    response = await client.patch(
        f"{URL}/{owner.id}",
        json={"role": "owner", "is_active": True, "full_name": "New Name"},
        headers=auth_header(owner),
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "New Name"


async def test_empty_patch_changes_nothing(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", role="cashier")
    response = await client.patch(f"{URL}/{staff.id}", json={}, headers=auth_header(owner))
    assert response.status_code == 200
    assert response.json()["role"] == "cashier"
    assert response.json()["is_active"] is True


async def test_null_values_in_patch_are_ignored(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", role="cashier")
    response = await client.patch(
        f"{URL}/{staff.id}", json={"is_active": None, "role": None}, headers=auth_header(owner)
    )
    assert response.status_code == 200
    assert response.json()["role"] == "cashier"
    assert response.json()["is_active"] is True


async def test_patch_cannot_change_username_or_password(client, db):
    owner = await create_user(db, username="boss", role="owner")
    staff = await create_user(db, username="c1", password="staffpass1", role="cashier")
    response = await client.patch(
        f"{URL}/{staff.id}",
        json={"username": "hacker", "password": "brand-new-pass"},
        headers=auth_header(owner),
    )
    assert response.status_code == 200
    assert response.json()["username"] == "c1"
    old = await client.post("/api/auth/login", json={"username": "c1", "password": "staffpass1"})
    assert old.status_code == 200
