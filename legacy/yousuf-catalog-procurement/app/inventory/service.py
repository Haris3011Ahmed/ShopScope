"""Database work for products and categories. Each function commits once at the end."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.inventory.schemas import CategoryCreate, ProductCreate
from app.models import Category, Product


class ProductNotFoundError(Exception):
    pass


class CategoryNotFoundError(Exception):
    pass


class CategoryExistsError(Exception):
    pass


async def list_products(
    db: AsyncSession,
    *,
    category_id: int | None = None,
    search: str | None = None,
    low_stock_only: bool = False,
    include_inactive: bool = False,
) -> list[Product]:
    query = select(Product)
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if search:
        # autoescape makes "%" and "_" in the search text match literally.
        query = query.where(Product.name.icontains(search.strip(), autoescape=True))
    if low_stock_only:
        query = query.where(Product.stock_quantity <= Product.min_threshold)
    result = await db.execute(query.order_by(Product.name, Product.id))
    return list(result.scalars().all())


async def get_product(db: AsyncSession, product_id: int) -> Product | None:
    return await db.get(Product, product_id)


async def _require_category(db: AsyncSession, category_id: int) -> None:
    if await db.get(Category, category_id) is None:
        raise CategoryNotFoundError


async def create_product(db: AsyncSession, data: ProductCreate) -> Product:
    await _require_category(db, data.category_id)
    product = Product(**data.model_dump())
    db.add(product)
    await db.commit()
    return product


async def update_product(db: AsyncSession, product_id: int, changes: dict) -> Product:
    product = await db.get(Product, product_id)
    if product is None:
        raise ProductNotFoundError
    if "category_id" in changes:
        await _require_category(db, changes["category_id"])
    for field, value in changes.items():
        setattr(product, field, value)
    await db.commit()
    return product


async def deactivate_product(db: AsyncSession, product_id: int) -> Product:
    """Soft delete: the row stays forever (old sales and purchases point at it)."""
    product = await db.get(Product, product_id)
    if product is None:
        raise ProductNotFoundError
    product.is_active = False
    await db.commit()
    return product


async def set_image_path(db: AsyncSession, product: Product, image_path: str) -> Product:
    product.image_path = image_path
    await db.commit()
    return product


async def list_categories(db: AsyncSession) -> list[Category]:
    result = await db.execute(select(Category).order_by(Category.name))
    return list(result.scalars().all())


async def create_category(db: AsyncSession, data: CategoryCreate) -> Category:
    name = data.name.strip()
    clash = await db.execute(select(Category.id).where(func.lower(Category.name) == name.lower()))
    if clash.scalar_one_or_none() is not None:
        raise CategoryExistsError
    category = Category(name=name)
    db.add(category)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise CategoryExistsError from None
    return category
