"""Tests for login, tokens and role checks."""

from datetime import timedelta

import pytest
from authlib.jose import JsonWebToken
from fastapi import Depends
from pydantic import BaseModel

from app.auth.dependencies import require_role
from app.auth.service import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.main import app
from tests.factories import auth_header, create_user

LOGIN_URL = "/api/auth/login"
ME_URL = "/api/auth/me"


class OkOut(BaseModel):
    ok: bool


# Two throwaway routes that exist only to test require_role.
@app.get(
    "/api/_test/owner-only",
    response_model=OkOut,
    dependencies=[Depends(require_role("owner"))],
)
async def _owner_only() -> OkOut:
    return OkOut(ok=True)


@app.get(
    "/api/_test/staff",
    response_model=OkOut,
    dependencies=[Depends(require_role("owner", "stock_keeper"))],
)
async def _staff_only() -> OkOut:
    return OkOut(ok=True)


# ---------- login ----------


async def test_login_with_correct_credentials(client, db):
    user = await create_user(db, username="ali", password="secret123", role="owner")
    response = await client.post(LOGIN_URL, json={"username": "ali", "password": "secret123"})
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"] == {
        "id": user.id,
        "username": "ali",
        "full_name": "Ali Khan",
        "role": "owner",
    }
    assert "hashed_password" not in body["user"]


async def test_login_with_wrong_password_is_401(client, db):
    await create_user(db, username="ali", password="secret123")
    response = await client.post(LOGIN_URL, json={"username": "ali", "password": "wrong-pass"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password"}


async def test_login_with_unknown_username_gives_same_401(client):
    response = await client.post(LOGIN_URL, json={"username": "nobody", "password": "secret123"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password"}


async def test_deactivated_user_cannot_log_in(client, db):
    await create_user(db, username="ali", password="secret123", is_active=False)
    response = await client.post(LOGIN_URL, json={"username": "ali", "password": "secret123"})
    assert response.status_code == 401


async def test_token_contains_sub_role_and_exp(client, db):
    user = await create_user(db, role="cashier")
    payload = decode_access_token(create_access_token(user))
    assert payload["sub"] == str(user.id)
    assert payload["role"] == "cashier"
    assert "exp" in payload


# ---------- /me ----------


async def test_me_with_valid_token(client, db):
    user = await create_user(db, username="sara", full_name="Sara Ahmed", role="cashier")
    response = await client.get(ME_URL, headers=auth_header(user))
    assert response.status_code == 200
    assert response.json() == {
        "id": user.id,
        "username": "sara",
        "full_name": "Sara Ahmed",
        "role": "cashier",
    }


async def test_me_without_token_is_401(client):
    response = await client.get(ME_URL)
    assert response.status_code == 401


async def test_me_with_garbage_token_is_401(client):
    response = await client.get(ME_URL, headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


async def test_me_with_expired_token_is_401(client, db):
    user = await create_user(db)
    expired = create_access_token(user, expires_delta=timedelta(hours=-1))
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


async def test_me_with_token_signed_by_someone_else_is_401(client, db):
    user = await create_user(db)
    forged = JsonWebToken(["HS256"]).encode(
        {"alg": "HS256"},
        {"sub": str(user.id), "role": "owner", "exp": 4102444800},
        "some-other-secret-key-that-is-not-ours",
    )
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {forged.decode()}"})
    assert response.status_code == 401


async def test_token_of_a_deactivated_user_stops_working(client, db):
    user = await create_user(db)
    headers = auth_header(user)
    assert (await client.get(ME_URL, headers=headers)).status_code == 200
    user.is_active = False
    await db.flush()
    assert (await client.get(ME_URL, headers=headers)).status_code == 401


# ---------- logout ----------


async def test_logout_returns_200(client):
    response = await client.post("/api/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"detail": "Logged out"}


# ---------- require_role ----------


async def test_owner_only_route_blocks_cashier_with_403(client, db):
    cashier = await create_user(db, username="c1", role="cashier")
    response = await client.get("/api/_test/owner-only", headers=auth_header(cashier))
    assert response.status_code == 403
    assert response.json() == {"detail": "Forbidden"}


async def test_owner_only_route_allows_owner(client, db):
    owner = await create_user(db, username="o1", role="owner")
    response = await client.get("/api/_test/owner-only", headers=auth_header(owner))
    assert response.status_code == 200


async def test_role_protected_route_without_token_is_401(client):
    response = await client.get("/api/_test/owner-only")
    assert response.status_code == 401


async def test_require_role_accepts_several_roles(client, db):
    owner = await create_user(db, username="o2", role="owner")
    keeper = await create_user(db, username="k1", role="stock_keeper")
    cashier = await create_user(db, username="c2", role="cashier")
    assert (await client.get("/api/_test/staff", headers=auth_header(owner))).status_code == 200
    assert (await client.get("/api/_test/staff", headers=auth_header(keeper))).status_code == 200
    assert (await client.get("/api/_test/staff", headers=auth_header(cashier))).status_code == 403


def test_require_role_rejects_a_misspelled_role():
    with pytest.raises(ValueError):
        require_role("boss")


# ---------- passwords ----------


async def test_password_is_hashed_and_verifiable():
    hashed = await hash_password("secret123")
    assert hashed != "secret123"
    assert await verify_password("secret123", hashed) is True
    assert await verify_password("wrong", hashed) is False
