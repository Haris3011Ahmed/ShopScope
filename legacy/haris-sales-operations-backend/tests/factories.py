"""Helpers that build test data. Import them in any test file."""

from app.auth.service import create_access_token, hash_password
from app.models import Category, Product, User


async def create_user(
    db,
    username: str = "ali",
    password: str = "secret123",
    role: str = "owner",
    full_name: str = "Ali Khan",
    is_active: bool = True,
) -> User:
    user = User(
        username=username,
        full_name=full_name,
        hashed_password=await hash_password(password),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    await db.flush()
    return user


def auth_header(user: User) -> dict[str, str]:
    """A ready-made login header:  client.get(url, headers=auth_header(user))"""
    return {"Authorization": f"Bearer {create_access_token(user)}"}


async def create_category(db, name: str = "Tea") -> Category:
    category = Category(name=name)
    db.add(category)
    await db.flush()
    return category


async def create_product(
    db,
    category_id: int,
    name: str = "Tapal 190g",
    cost_price: float = 320.0,
    sell_price: float = 355.0,
    stock_quantity: int = 10,
    min_threshold: int = 5,
    is_active: bool = True,
) -> Product:
    product = Product(
        name=name,
        category_id=category_id,
        cost_price=cost_price,
        sell_price=sell_price,
        stock_quantity=stock_quantity,
        min_threshold=min_threshold,
        is_active=is_active,
    )
    db.add(product)
    await db.flush()
    return product
